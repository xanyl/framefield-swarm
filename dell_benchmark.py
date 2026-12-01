#!/usr/bin/env python3
"""Measure a two-worker captioned render on this computer. Uses local assets only."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "skills" / "swarm" / "scripts"
SAMPLE = ROOT / "examples" / "radio-check"


def run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New benchmark directory")
    parser.add_argument("--jobs", type=int, choices=[1, 2, 3], default=2)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists():
        parser.error("Choose a new benchmark directory.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        movie = stage / "radio-check.mp4"
        before = time.monotonic()
        result = run([sys.executable, str(SCRIPTS / "swarm.py"), "pipeline", str(SAMPLE / "project.json"),
                      "--jobs", str(args.jobs), "-o", str(movie)])
        elapsed = time.monotonic() - before
        report = json.loads(result.stdout)
        for key in ("movie", "proof"):
            report[key] = Path(report[key]).name
        if (report["width"], report["height"], report["video_codec"], report["audio_codecs"]) != (720, 1280, "h264", ["aac"]):
            raise ValueError("Unexpected format or missing soundtrack.")
        volume = run([os.environ.get("FFMPEG", "ffmpeg"), "-hide_banner", "-nostats", "-i", str(movie),
                      "-af", "volumedetect", "-f", "null", "-"]).stderr
        peak = float(re.search(r"max_volume: ([-.\d]+) dB", volume)[1])
        if peak <= -75:
            raise ValueError("Sample soundtrack is silent or near silent.")
        sys.path.insert(0, str(SCRIPTS))
        from captions import load_srt
        cues = load_srt(SAMPLE / "subtitles.srt").cues
        script = (SAMPLE / "script.txt").read_text(encoding="utf-8").split()
        if " ".join(cue.text for cue in cues).split() != script or cues[-1].end > report["video_seconds"]:
            raise ValueError("Caption wording or timing does not match the sample.")
        gpu = shutil.which("nvidia-smi")
        gpu_info = None
        if gpu:
            probe = subprocess.run([gpu, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                                   capture_output=True, text=True, timeout=20)
            if probe.returncode == 0:
                gpu_info = probe.stdout.strip()
        report.update(os=platform.platform(), cpu_threads=os.cpu_count(), gpu=gpu_info, jobs=args.jobs,
                      render_and_qa_seconds=round(elapsed, 2), audio_peak_dbfs=peak, caption_count=len(cues),
                      voice_source="Included WAV; voice generation speed is measured separately.")
        (stage / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        stage.rename(out)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Benchmark failed: {exc.stderr}")
    except (OSError, ValueError) as exc:
        sys.exit(f"Benchmark failed: {exc}")
