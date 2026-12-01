"""Rebuild the edit from current voice takes. Run after changing dialogue or cast."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT.parents[1] / "skills" / "swarm" / "scripts"
FPS = 24


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rhubarb", default="rhubarb", help="Path to Rhubarb Lip Sync")
    args = p.parse_args()
    takes = json.loads((ROOT/"timings.json").read_text(encoding="utf-8"))
    script = "\n".join(row["text"] for row in takes["lines"]) + "\n"
    (ROOT/"script.txt").write_text(script, encoding="utf-8")
    subprocess.run([sys.executable, str(SCRIPTS/"captions.py"), str(ROOT/"script.txt"),
                    "--timings", str(ROOT/"timings.json"), "-o", str(ROOT/"subtitles.srt")], check=True)
    recognition = subprocess.run([args.rhubarb, "-q", "-f", "json", "-d", "script.txt", "voice.wav"],
                                 cwd=ROOT, check=True, stdout=subprocess.PIPE)
    cues = json.loads(recognition.stdout)
    # Keep paths portable in the published cue track.
    save(ROOT/"mouth.json", dict(mouthCues=cues["mouthCues"]))
    starts = [0] + [max(1, round(row["start"]*FPS)-2) for row in takes["lines"][1:]]
    ends = starts[1:] + [math.ceil(takes["duration"]*FPS)]
    shots = []
    for i, (start, stop) in enumerate(zip(starts, ends)):
        path = ROOT/f"take_{i+1}.py"
        path.write_text("from radio import draw_radio\n\n\n"
                        f"def draw(frame, t, duration):\n    draw_radio(frame, t + {start} / {FPS}, {i})\n",
                        encoding="utf-8")
        shots.append(dict(file=path.name, duration=(stop-start)/FPS))
    save(ROOT/"project.json", dict(version=1,width=720,height=1280,fps=FPS,scenes=shots,
                                   audio="voice.wav",captions="subtitles.srt"))


if __name__ == "__main__":
    main()
