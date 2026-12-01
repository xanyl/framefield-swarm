#!/usr/bin/env python3
"""Turn a brief, timed cast dialogue, or a saved storyboard into a vertical MP4."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import wave

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
PALETTES = ("ink", "paper", "violet")
MOTIONS = ("orbit", "wave", "ripple")


def object_schema(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def array_schema(items, low=1, high=48):
    return {"type": "array", "items": items, "minItems": low, "maxItems": high}


TEXT = {"type": "string", "minLength": 1}
CARD = object_schema(title={"type": "string", "minLength": 1, "maxLength": 66},
                     motion={"enum": list(MOTIONS)}, palette={"enum": list(PALETTES)},
                     duration={"type": "number", "minimum": 2, "maximum": 12})
LINE = object_schema(speaker=TEXT, preset={"enum": ["Ryan", "Serena", "Aiden", "Vivian"]},
                     language=TEXT, text=TEXT, direction=TEXT,
                     pause_after={"type": "number", "minimum": 0.05, "maximum": 1.5})


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ask(host, prompt, model, schema):
    """Hosts produce data only. Run each call in an empty scratch directory."""
    with tempfile.TemporaryDirectory(prefix="framefield-author-") as tmp:
        if host == "ollama":
            if not model:
                raise ValueError("--host ollama needs --model naming a downloaded local model.")
            data = dict(model=model, stream=False, format=schema, options={"temperature": 0.25},
                        messages=[dict(role="user", content=prompt)])
            req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                                         data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as reply:
                raw = json.load(reply)["message"]["content"]
        else:
            prompt += "\nRequired JSON schema: " + json.dumps(schema)
            result = Path(tmp) / "answer.txt"
            if host == "codex":
                cmd = ["codex", "exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only",
                       "--output-last-message", str(result)]
            elif host == "claude":
                cmd = ["claude", "-p", "--output-format", "text", "--tools", "", "--no-session-persistence"]
            elif host == "muse":
                cmd = ["muse", "exec", "--no-session-log", "--disable-web-tools"]
            else:
                cmd = ["gemini", "--output-format", "text", "--approval-mode", "plan", "--prompt"]
            if model:
                if host == "muse":
                    cmd.extend(["--model", model])
                else:
                    cmd[1:1] = ["--model", model]
            cmd.append(prompt)
            call = subprocess.run(cmd, cwd=tmp, stdout=subprocess.PIPE, text=True, timeout=600, check=True)
            raw = result.read_text(encoding="utf-8") if result.exists() else call.stdout
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.partition("\n")[2].rsplit("```", 1)[0].strip()
        return json.loads(raw)


def make_cards(args, brief, words):
    if args.storyboard:
        return json.loads(args.storyboard.read_text(encoding="utf-8"))["shots"]
    if args.host == "script":
        beats = words or [line for line in brief.splitlines() if line.strip()]
        return [dict(title=line if len(line) <= 66 else line[:63].rsplit(" ", 1)[0] + "…",
                     motion=MOTIONS[i % len(MOTIONS)], palette=PALETTES[i % len(PALETTES)],
                     duration=max(2.5, len(line.split())/2.7))
                for i, line in enumerate(beats)]
    context = json.dumps(dict(brief=brief, supplied_lines=words), ensure_ascii=False)
    plan = ask(args.host, 'You direct a vertical short. Return JSON only: {"beats":["..."]}. '
               'Give 2 to 6 concise visual beats. If supplied_lines exist, return exactly one beat per line. '
               'Do not invoke tools. Brief and source text follow.\n' + context, args.model,
               object_schema(beats=array_schema(TEXT, len(words) or 2, len(words) or 6)))["beats"]
    if not isinstance(plan, list) or not 1 <= len(plan) <= 48 or (words and len(plan) != len(words)):
        raise ValueError("Director returned an invalid number of beats.")

    def design(item):
        i, beat = item
        prompt = ('Design one kinetic title card for a vertical film. Return only JSON with title '
                  '(a headline naming the distinct action of your assigned beat, up to 66 characters), motion (orbit, wave or ripple), palette '
                  '(ink, paper or violet), and duration (seconds, 2 through 12). No tools.\n' +
                  json.dumps(dict(brief=brief, all_beats=plan, your_beat=beat, index=i)))
        return ask(args.host, prompt, args.model, CARD)
    with ThreadPoolExecutor(max_workers=min(args.jobs, len(plan))) as pool:
        return list(pool.map(design, enumerate(plan)))


def validate_cards(cards):
    if not isinstance(cards, list) or not 1 <= len(cards) <= 48:
        raise ValueError("A storyboard needs between 1 and 48 shots.")
    for c in cards:
        if not isinstance(c["title"], str) or not 0 < len(c["title"].strip()) <= 80:
            raise ValueError("Each shot needs a title of 1 to 80 characters.")
        if c["motion"] not in MOTIONS or c["palette"] not in PALETTES:
            raise ValueError(f"Choose a motion from {MOTIONS} and a palette from {PALETTES}.")
        if not 0.15 <= float(c["duration"]) <= 300:
            raise ValueError("Shot duration must be between 0.15 and 300 seconds.")


def pipeline(args, folder):
    if args.jobs < 1:
        raise ValueError("--jobs must be positive.")
    if bool(args.cast) != bool(args.dialogue):
        raise ValueError("Provide --cast and --dialogue together.")
    if args.dialogue and any((args.audio, args.script, args.timings)):
        raise ValueError("Cast dialogue provides the audio, exact script and measured timing.")
    if args.narrate and any((args.dialogue, args.audio, args.timings)):
        raise ValueError("--narrate creates the performance. Choose it or an existing cast/audio.")
    if args.timings and not args.audio:
        raise ValueError("--timings requires a matching --audio WAV.")
    timings_path, audio = None, None
    words = []
    if args.script:
        shutil.copyfile(args.script, folder / "script.txt")
        words = [x.strip() for x in args.script.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    if args.dialogue:
        for key, path in (("cast", args.cast), ("dialogue", args.dialogue)):
            shutil.copyfile(path, folder / (key + ".json"))
        words = [e["text"] for e in json.loads(args.dialogue.read_text(encoding="utf-8"))["lines"]]
    if args.timings:
        timings_path = folder / "timings.json"
        shutil.copyfile(args.timings, timings_path)
        timed_words = [e["text"] for e in json.loads(timings_path.read_text(encoding="utf-8"))["lines"]]
        if args.script and " ".join(" ".join(words).split()) != " ".join(" ".join(timed_words).split()):
            raise ValueError("The script and the timed words differ.")
        words = timed_words
    if not (args.storyboard or args.brief or words):
        raise ValueError("Supply --brief, --storyboard, --script or --dialogue with --cast.")
    if args.narrate:
        if args.host == "script" or args.storyboard:
            if not words:
                if args.storyboard:
                    words = [s["title"] for s in json.loads(args.storyboard.read_text(encoding="utf-8"))["shots"]]
                else:
                    words = [s for s in args.brief.splitlines() if s.strip()]
            lines = [dict(speaker="Narrator", text=w, direction="Warm, natural, clear delivery.") for w in words]
            voices = {"Narrator": {"preset": "Ryan", "language": "English"}}
        else:
            task = ('Write a short spoken performance. Return only a JSON object with a lines array. '
                    'Each line needs speaker (a character name), preset, language (a language name), '
                    'text, direction (a playable emotional change), and pause_after in seconds. '
                    'Give separate roles distinct presets and keep each cast voice consistent. '
                    'Use only the exact supplied text in order when supplied_lines exists. Otherwise '
                    'write 2 through 6 dialogue lines that answer the brief. No tools.\n')
            schema = object_schema(lines=array_schema(LINE, len(words) or 2, len(words) or 6))
            performance = ask(args.host, task + json.dumps(dict(brief=args.brief, supplied_lines=words)),
                              args.model, schema)
            lines = performance["lines"]
            voices = {}
            for line in lines:
                role = line["speaker"]
                if role not in voices:
                    preferred = line["preset"]
                    used = {voice["preset"] for voice in voices.values()}
                    if preferred in used:
                        preferred = next((pres for pres in LINE["properties"]["preset"]["enum"] if pres not in used), preferred)
                    voices[role] = {"preset": preferred, "language": line["language"]}
                line.pop("preset")
                line.pop("language")
            if not 1 <= len(lines) <= 48 or (words and len(lines) != len(words)):
                raise ValueError("The number of directed takes differs from the supplied script.")
            for line, exact in zip(lines, words):
                line["text"] = exact
        words = [line["text"] for line in lines]
        save(folder/"cast.json", {"voices": voices})
        save(folder/"dialogue.json", {"lines": lines})
    cards = make_cards(args, args.brief or "", words)
    validate_cards(cards)
    if args.dialogue or args.narrate:
        timings_path, audio = folder/"timings.json", folder/"voice.wav"
        cmd = [args.voice_python, str(HERE/"voices.py"), "--cast", str(folder/"cast.json"),
               "--dialogue", str(folder/"dialogue.json"), "--output", str(audio),
               "--timings", str(timings_path)]
        if args.voice_model:
            cmd.extend(["--model", args.voice_model])
        subprocess.run(cmd, check=True)
    elif args.audio:
        audio = folder/"voice.wav"
        shutil.copyfile(args.audio, audio)
    fps = 24
    frames = [max(1, round(float(c["duration"])*fps)) for c in cards]
    if audio:
        with wave.open(str(audio), "rb") as wav:
            audio_frames = math.ceil(wav.getnframes() / wav.getframerate() * fps)
        frames[-1] += max(0, audio_frames-sum(frames))
        if timings_path:
            rows = json.loads(timings_path.read_text(encoding="utf-8"))["lines"]
            if not rows or rows[-1]["end"] > audio_frames/fps + .001:
                raise ValueError("The caption track exceeds the supplied WAV.")
            if len(rows) == len(cards):
                bounds = [0] + [round(float(row["start"])*fps) for row in rows[1:]] + [audio_frames]
                frames = [b-a for a,b in zip(bounds, bounds[1:])]
                if min(frames) < 1:
                    raise ValueError("Voice turns are too close for one shot per turn at 24 fps.")
    for c, n in zip(cards, frames):
        c["duration"] = n/fps
    save(folder/"storyboard.json", dict(shots=cards))
    shutil.copyfile(ASSETS/"motion_card.py", folder/"motion_card.py")
    scenes = []
    for i, card in enumerate(cards):
        # Trusted fixed program, with user/model text kept in a JSON data file.
        path = folder/f"shot_{i+1:02d}.py"
        path.write_text('import json\nfrom pathlib import Path\nfrom motion_card import paint\n\n'
                        'SHOTS = json.loads((Path(__file__).parent / "storyboard.json").read_text(encoding="utf-8"))["shots"]\n'
                        f'\ndef draw(frame, t, duration):\n    paint(frame, t, duration, SHOTS[{i}], {i}, len(SHOTS))\n',
                        encoding="utf-8")
        scenes.append(dict(file=path.name, duration=card["duration"]))
    project = dict(version=1, width=720, height=1280, fps=fps, scenes=scenes)
    if audio:
        project["audio"] = audio.name
    if timings_path or args.script:
        srt = folder/"subtitles.srt"
        src = ["--timings", str(timings_path)] if timings_path else [str(folder/"script.txt"), "--duration", str(sum(frames)/fps)]
        subprocess.run([sys.executable, str(HERE/"captions.py"), *src, "-o", str(srt)], check=True)
        project["captions"] = srt.name
    save(folder/"project.json", project)
    subprocess.run([sys.executable, str(HERE/"swarm.py"), "pipeline", str(folder/"project.json"),
                    "-o", str(folder/"film.mp4"), "-j", str(args.jobs)], check=True, stdout=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True, help="New output directory")
    p.add_argument("--host", choices=["script","ollama","codex","muse","gemini","claude"], default="script")
    p.add_argument("--brief", help="Creative brief; in script mode, use one card per line")
    p.add_argument("--storyboard", type=Path, help="Replay saved shot decisions")
    p.add_argument("--script", type=Path)
    p.add_argument("--audio", type=Path, help="PCM WAV for a pre-recorded performance")
    p.add_argument("--timings", type=Path)
    p.add_argument("--narrate", action="store_true", help="Direct and synthesize a local performance from the brief or script")
    p.add_argument("--cast", type=Path)
    p.add_argument("--dialogue", type=Path)
    local_python = Path.cwd() / ".voice" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    voice_python = os.environ.get("FRAMEFIELD_VOICE_PYTHON") or (str(local_python) if local_python.is_file() else sys.executable)
    p.add_argument("--voice-python", default=voice_python)
    p.add_argument("--voice-model", help="Optional local path or Hugging Face model ID")
    p.add_argument("--model", help="Director and shot writer model for the selected host")
    p.add_argument("--jobs", type=int, default=3)
    args = p.parse_args()
    try:
        dest = args.out.resolve()
        if dest.exists():
            raise ValueError(f"Choose a new output directory: {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".framefield-") as tmp:
            folder = Path(tmp)/"film"
            folder.mkdir()
            pipeline(args, folder)
            folder.rename(dest)
        print(json.dumps(dict(movie=str(dest/"film.mp4"), project=str(dest/"project.json"),
                              proof=str(dest/"film.proof.png")), indent=2))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, wave.Error) as exc:
        p.exit(1, f"automate: {exc}\n")


if __name__ == "__main__":
    main()
