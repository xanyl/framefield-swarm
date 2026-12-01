#!/usr/bin/env python3
"""Render trusted Pillow scenes to a video using independent local workers."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
import importlib.util
import json
import math
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Optional


class RenderError(Exception):
    """A problem that can be explained at the command line."""


@dataclass(frozen=True)
class Scene:
    index: int
    path: Path
    duration: float
    frames: int


@dataclass(frozen=True)
class Project:
    root: Path
    width: int
    height: int
    fps: int
    scenes: list[Scene]
    audio: Optional[Path]
    captions: Optional[Path]


def executable(name):
    setting = name.upper()
    program = os.environ.get(setting, name)
    found = shutil.which(program)
    if not found:
        raise RenderError(f"Cannot find {program!r}. Install FFmpeg with ffprobe, "
                          f"add it to PATH, or set {setting} to the executable.")
    return str(Path(found).resolve())


def run_tool(command, cwd=None):
    result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RenderError(f"{Path(command[0]).name} failed ({result.returncode}): "
                          f"{detail[-3000:]}")
    return result.stdout


def pillow():
    try:
        from PIL import Image
    except ImportError as error:
        raise RenderError("Install Pillow in the Python environment running swarm.py.") from error
    if tuple(int(x) for x in Image.__version__.split(".")[:2]) < (10, 1):
        raise RenderError("The renderer needs Pillow 10.1 or newer for scalable text.")
    return Image


def check_encoders(ffmpeg):
    lines = run_tool([ffmpeg, "-hide_banner", "-encoders"]).splitlines()
    available = {parts[1] for line in lines if len(parts := line.split()) > 1}
    missing = {"libx264", "aac"} - available
    if missing:
        raise RenderError("FFmpeg needs these encoders: " + ", ".join(sorted(missing)))


def doctor():
    problems = []
    try:
        print(f"Pillow {pillow().__version__}")
    except RenderError as error:
        problems.append(str(error))
    for name in ("ffmpeg", "ffprobe"):
        try:
            program = executable(name)
            print(run_tool([program, "-version"]).splitlines()[0])
            if name == "ffmpeg":
                check_encoders(program)
        except RenderError as error:
            problems.append(str(error))
    if problems:
        raise RenderError("\n".join(problems))


def read_project(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise RenderError(f"Invalid JSON in {path}: {error}") from error
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise RenderError("Expected a project object with integer version 1.")
    for key in ("width", "height", "fps"):
        if type(data.get(key)) is not int or data[key] <= 0:
            raise RenderError(f"{key} must be a positive integer.")
    width, height, fps = (data[key] for key in ("width", "height", "fps"))
    if width % 2 or height % 2:
        raise RenderError("width and height must be even for H.264 yuv420p.")
    if not isinstance(data.get("scenes"), list) or not data["scenes"]:
        raise RenderError("scenes must be a nonempty array.")
    root = path.resolve().parent

    def local_file(value, suffix, label):
        if not isinstance(value, str) or not value or Path(value).is_absolute():
            raise RenderError(f"{label} must be a relative {suffix} file path.")
        resolved = (root / value).resolve()
        if resolved.suffix.lower() != suffix or not resolved.is_file():
            raise RenderError(f"{label} requires an existing {suffix} file: {resolved}")
        return resolved

    scenes = []
    for index, row in enumerate(data["scenes"]):
        label = f"scene {index + 1}"
        if not isinstance(row, dict):
            raise RenderError(f"{label} must be an object.")
        source = local_file(row.get("file"), ".py", f"{label} file")
        seconds = row.get("duration")
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
            raise RenderError(f"{label} duration must be a positive finite number of seconds.")
        frames = int((Decimal(str(seconds)) * fps).to_integral_value(rounding=ROUND_HALF_UP))
        if frames < 1:
            raise RenderError(f"{label} duration rounds to zero frames at {fps} fps.")
        scenes.append(Scene(index, source, float(seconds), frames))
    audio = local_file(data["audio"], ".wav", "audio") if "audio" in data else None
    captions = local_file(data["captions"], ".srt", "captions") if "captions" in data else None
    return Project(root, width, height, fps, scenes, audio, captions)


def segment_name(index):
    return f"scene-{index:06d}.mp4"


def encode_scene(task):
    scene, root, width, height, fps, directory, ffmpeg, captions, start_frame = task
    scene_label = f"Scene {scene.index + 1} ({scene.path.name})"
    try:
        # Each scene gets a fresh interpreter. Local helpers may share module names.
        sys.dont_write_bytecode = True
        if captions:
            from captions import load_srt, overlay_caption
            cues = load_srt(captions)
        sys.path[:0] = [str(scene.path.parent), str(root)]
        spec = importlib.util.spec_from_file_location("_framefield_scene", scene.path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        if not callable(getattr(module, "draw", None)):
            raise RenderError("expected a draw(frame, t, duration) function.")
        image = pillow()
        output = directory / segment_name(scene.index)
        command = [
            ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
            "-framerate", str(fps), "-i", "pipe:0", "-an", "-filter_threads", "1",
            "-c:v", "libx264", "-threads", "1", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-video_track_timescale", str(fps * 1000), str(output)
        ]
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=errors)
            try:
                for number in range(scene.frames):
                    frame = image.new("RGB", (width, height))
                    try:
                        module.draw(frame, number / fps, scene.duration)
                        if captions:
                            overlay_caption(frame, cues, (start_frame + number) / fps)
                    except Exception as error:
                        raise RenderError(f"frame {number} at {number / fps:.3f}s: "
                                          f"{type(error).__name__}: {error}") from error
                    process.stdin.write(frame.tobytes())
                process.stdin.close()
                status = process.wait()
            except BrokenPipeError:
                status = process.wait()
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                if not process.stdin.closed:
                    try:
                        process.stdin.close()
                    except BrokenPipeError:
                        pass
            if status:
                errors.seek(0)
                raise RenderError(errors.read().decode(errors="replace").strip() or
                                  f"FFmpeg exited with status {status}.")
        return scene.index
    except Exception as error:
        raise RenderError(f"{scene_label}: {error}") from error


def encode_all(project, directory, jobs, ffmpeg):
    workers = min(jobs, len(project.scenes), os.cpu_count() or 1)
    tasks = []
    start_frame = 0
    for scene in project.scenes:
        tasks.append((scene, project.root, project.width, project.height, project.fps,
                      directory, ffmpeg, project.captions, start_frame))
        start_frame += scene.frames
    print(f"Rendering {len(tasks)} scene(s) using {workers} local worker(s).", file=sys.stderr)
    context = multiprocessing.get_context("spawn")
    with context.Pool(workers, maxtasksperchild=1) as pool:
        for index in pool.imap_unordered(encode_scene, tasks, chunksize=1):
            print(f"Rendered scene {index + 1}/{len(tasks)}.", file=sys.stderr)


def assemble(project, directory, frames, ffmpeg):
    # Only generated filenames enter the concat manifest. Explicit durations avoid
    # accumulating the millisecond rounding of each MP4 container.
    listing = directory / "segments.txt"
    listing.write_text("".join(f"file '{segment_name(scene.index)}'\n"
                               f"duration {scene.frames / project.fps:.9f}\n"
                               for scene in project.scenes), encoding="ascii")
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror",
               "-f", "concat", "-safe", "1", "-i", listing.name]
    if project.audio:
        samples = round(Fraction(frames * 48000, project.fps))
        command += ["-i", str(project.audio), "-map", "0:v:0", "-map", "1:a:0",
                    "-af", f"aresample=48000,apad,atrim=end_sample={samples}",
                    "-c:a", "aac", "-b:a", "160k"]
    else:
        command += ["-map", "0:v:0", "-an"]
    result = directory / "assembled.mp4"
    command += ["-c:v", "copy", "-video_track_timescale", str(project.fps * 1000),
                "-movflags", "+faststart", str(result)]
    run_tool(command, cwd=directory)
    return result


def check_video(path, ffmpeg, ffprobe):
    if not path.is_file():
        raise RenderError(f"Video file does not exist: {path}")
    data = json.loads(run_tool([ffprobe, "-v", "error", "-show_streams", "-of", "json",
                                str(path.resolve())]))
    videos = [s for s in data["streams"] if s["codec_type"] == "video"]
    audio = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(videos) != 1:
        raise RenderError(f"Expected one video stream, found {len(videos)}.")
    video = videos[0]
    # Decode every stream and count actual output frames, including partial or
    # corrupt containers whose metadata may still claim a full-length movie.
    progress = run_tool([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
                         "-xerror", "-err_detect", "explode", "-threads", "1",
                         "-i", str(path.resolve()), "-map", "0:v:0", "-map", "0:a?",
                         "-fps_mode", "passthrough", "-progress", "pipe:1", "-nostats",
                         "-f", "null", "-"])
    counts = [int(line[6:]) for line in progress.splitlines() if line.startswith("frame=")]
    if not counts or counts[-1] < 1:
        raise RenderError("No video frames decoded.")
    if video.get("nb_frames", "N/A") != "N/A" and int(video["nb_frames"]) != counts[-1]:
        raise RenderError(f"Container declares {video['nb_frames']} frames, decoded {counts[-1]}.")
    return {"width": video["width"], "height": video["height"],
            "fps": video["avg_frame_rate"], "frames_decoded": counts[-1],
            "video_codec": video["codec_name"], "audio_codecs": [s["codec_name"] for s in audio],
            "video_seconds": float(video["duration"]) if "duration" in video else None,
            "audio_seconds": [float(s["duration"]) if "duration" in s else None for s in audio]}


@contextmanager
def publication_lock(directory):
    # Serialize only the short final rename step. On POSIX the directory itself
    # is lockable. Windows locks a byte of a persistent, hidden-by-name file.
    if os.name == "nt":
        import msvcrt
        with (directory / ".framefield-publish.lock").open("a+b") as handle:
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            os.close(descriptor)


def publish(movie, output, sheet=None):
    proof_path = output.with_suffix(".proof.png")
    with publication_lock(output.parent):
        if sheet is None:
            os.replace(movie, output)
            return
        # Keep the old proof until the MP4 commit point has succeeded. A failed
        # rename (for example an open target on Windows) restores the old pair.
        backup = sheet.parent / "previous-proof.png"
        if proof_path.exists():
            shutil.copy2(proof_path, backup)
        os.replace(sheet, proof_path)
        try:
            os.replace(movie, output)
        except BaseException:
            if backup.exists():
                os.replace(backup, proof_path)
            else:
                proof_path.unlink()
            raise


def render(args):
    if args.jobs < 1:
        raise RenderError("--jobs must be at least 1.")
    output = args.output.resolve()
    if output.suffix.lower() != ".mp4":
        raise RenderError("--output must be an .mp4 path.")
    project = read_project(args.project)
    pipeline = args.command in ("pipeline", "/swarm")
    if pipeline and project.height <= project.width:
        raise RenderError("pipeline requires a vertical canvas (height greater than width).")
    ffmpeg, ffprobe = executable("ffmpeg"), executable("ffprobe")
    pillow()
    check_encoders(ffmpeg)
    output.parent.mkdir(parents=True, exist_ok=True)
    frames = sum(scene.frames for scene in project.scenes)
    with tempfile.TemporaryDirectory(prefix=".framefield-", dir=output.parent) as tmp:
        directory = Path(tmp)
        encode_all(project, directory, args.jobs, ffmpeg)
        movie = assemble(project, directory, frames, ffmpeg)
        report = check_video(movie, ffmpeg, ffprobe)
        expected = (project.width, project.height, frames, ["aac"] if project.audio else [])
        actual = (report["width"], report["height"], report["frames_decoded"], report["audio_codecs"])
        if (actual != expected or report["video_codec"] != "h264" or
                Fraction(report["fps"]) != project.fps):
            raise RenderError(f"Output verification failed. Expected {expected}, got {actual}.")
        seconds = frames / project.fps
        tolerance = max(1 / project.fps, 0.003)
        for duration in [report["video_seconds"], *report["audio_seconds"]]:
            if duration is None or abs(duration - seconds) > tolerance:
                raise RenderError(f"Stream duration {duration} differs from the {seconds:.4f}s timeline.")
        sheet = None
        if pipeline:
            sys.dont_write_bytecode = True
            from proof import make_sheet
            sheet = directory / "proof.png"
            try:
                make_sheet(movie, sheet, 9)
                with pillow().open(sheet) as proof:
                    proof.verify()
            except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError,
                    subprocess.CalledProcessError) as error:
                raise RenderError(f"Could not produce the timestamped contact sheet: {error}") from error
        publish(movie, output, sheet)
    if pipeline:
        print(json.dumps({"movie": str(output), "proof": str(output.with_suffix(".proof.png")),
                          **report}, indent=2))
    else:
        print(f"{output} ({frames} frames, {seconds:g}s)")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    make = commands.add_parser("render", help="render a trusted scene manifest")
    pipeline = commands.add_parser("pipeline", aliases=["/swarm"], help="render and verify a vertical movie and its proof sheet")
    for command in (make, pipeline):
        command.add_argument("project", type=Path)
        command.add_argument("--output", "-o", type=Path, required=True)
        command.add_argument("--jobs", "-j", type=int, default=min(4, os.cpu_count() or 1),
                             help="maximum parallel scene workers (default up to four)")
    verify = commands.add_parser("check", help="probe and fully decode a video and its audio")
    verify.add_argument("video", type=Path)
    commands.add_parser("doctor", help="check the open-source renderer dependencies")
    args = cli.parse_args()
    try:
        if args.command == "doctor":
            doctor()
        elif args.command == "check":
            report = check_video(args.video, executable("ffmpeg"), executable("ffprobe"))
            print(json.dumps(report, indent=2))
        else:
            render(args)
    except (RenderError, OSError) as error:
        cli.exit(1, f"swarm: {error}\n")
    except KeyboardInterrupt:
        cli.exit(130, "swarm: interrupted\n")


if __name__ == "__main__":
    main()
