#!/usr/bin/env python3
"""Build subtitles from supplied text or measured voice takes, and draw SRT cues."""
import argparse
import json
import math
import os
import re
import tempfile
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from PIL import ImageDraw, ImageFont


class Cue(NamedTuple):
    start: float
    end: float
    text: str


class Timeline(NamedTuple):
    starts: tuple
    cues: tuple


STAMP = r"(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})"
INTERVAL = re.compile(rf"^\s*{STAMP}\s+-->\s+{STAMP}\s*$")


def seconds(values):
    h, m, s, ms = map(int, values)
    return h * 3600 + m * 60 + s + ms / 1000


def load_srt(path):
    text = Path(path).read_text(encoding="utf-8-sig").strip()
    cues = []
    for i, block in enumerate(re.split(r"\n\s*\n", text), start=1):
        lines = block.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        match = INTERVAL.match(lines[0]) if lines else None
        if not match or len(lines) < 2:
            raise ValueError(f"Malformed SRT cue {i} in {path}.")
        start, end = seconds(match.groups()[:4]), seconds(match.groups()[4:])
        if start >= end or (cues and start < cues[-1].end):
            raise ValueError(f"Cue {i} must have positive duration and follow the preceding cue.")
        cues.append(Cue(start, end, "\n".join(lines[1:])))
    return Timeline(tuple(c.start for c in cues), tuple(cues))


def phrases(text):
    result = []
    for line in text.splitlines():
        for sentence in re.split(r"(?<=[.!?。！？])\s+", line.strip()):
            words = sentence.split()
            chunk = []
            for word in words:
                if chunk and len(" ".join(chunk)) + 1 + len(word) > 50:
                    result.append(" ".join(chunk))
                    chunk = []
                chunk.append(word)
            if chunk:
                result.append(" ".join(chunk))
    return result


def fit_phrases(text, start, end):
    parts = phrases(text)
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end and parts):
        raise ValueError("Each captioned take needs text and a finite, positive time range.")
    weights = [max(1, len(p)) for p in parts]
    total = sum(weights)
    used, previous = 0, round(start * 1000)
    for part, weight in zip(parts, weights):
        used += weight
        stop = round((start + (end - start) * used / total) * 1000)
        if stop <= previous:
            raise ValueError("The time range is too short to represent all captions in SRT.")
        yield Cue(previous / 1000, stop / 1000, part)
        previous = stop


def stamp(t):
    seconds_all, ms = divmod(round(t * 1000), 1000)
    minutes, s = divmod(seconds_all, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def write_subtitles(cues, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, mode="w", encoding="utf-8",
                                     delete=False, newline="\n") as tmp:
        filename = Path(tmp.name)
        for i, cue in enumerate(cues, start=1):
            if i > 1:
                tmp.write("\n")
            tmp.write(f"{i}\n{stamp(cue.start)} --> {stamp(cue.end)}\n{cue.text}\n")
    try:
        load_srt(filename)
        filename.replace(dest)
    finally:
        filename.unlink(missing_ok=True)


@lru_cache(maxsize=64)
def caption_font(size, name):
    return ImageFont.truetype(name, size) if name else ImageFont.load_default(size=size)


def wrap_caption(ink, text, font, width):
    out = []
    for paragraph in text.splitlines():
        line = ""
        for word in paragraph.split():
            candidate = (line + " " + word).strip()
            if line and ink.textlength(candidate, font=font) > width:
                out.append(line)
                line = ""
            candidate = f"{line} {word}".strip()
            if ink.textlength(candidate, font=font) <= width:
                line = candidate
                continue
            # Unbroken strings (including CJK) can span more than a full line.
            for char in word:
                if line and ink.textlength(line + char, font=font) > width:
                    out.append(line)
                    line = ""
                line += char
        if line:
            out.append(line)
    return out


def overlay_caption(frame, timeline, t):
    index = bisect_right(timeline.starts, t) - 1
    if index < 0 or t >= timeline.cues[index].end:
        return
    ink = ImageDraw.Draw(frame)
    w, h = frame.size
    size = max(10, round(w * 0.053))
    max_width = max(10, round(w * 0.81))
    while True:
        font = caption_font(size, os.environ.get("FRAMEFIELD_CAPTION_FONT"))
        lines = wrap_caption(ink, timeline.cues[index].text, font, max_width)
        if len(lines) <= 2 or size <= max(9, round(w * 0.034)):
            break
        size = max(9, size - 2)
    if not lines:
        return
    msg = "\n".join(lines)
    gap = max(2, round(size * 0.21))
    l, top, r, bottom = ink.multiline_textbbox((0, 0), msg, font=font, spacing=gap, align="center")
    px, py = max(3, round(size * 0.49)), max(3, round(size * 0.28))
    base = round(h * 0.855)
    x = (w - r + l) / 2 - l
    y = base - bottom
    ink.rounded_rectangle((x+l-px, y+top-py, x+r+px, base+py),
                          radius=py, fill=(22, 24, 29))
    ink.multiline_text((x, y), msg, font=font, spacing=gap, align="center", fill=(255, 252, 245))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("script", type=Path, nargs="?")
    p.add_argument("--duration", type=float, help="Silent/script-only film duration in seconds")
    p.add_argument("--timings", type=Path, help="Measured start/end/text records under a lines key")
    p.add_argument("-o", "--output", type=Path, required=True)
    args = p.parse_args()
    try:
        if args.timings:
            if args.duration is not None:
                raise ValueError("Choose measured timings or a total duration.")
            records = json.loads(args.timings.read_text(encoding="utf-8"))["lines"]
            if args.script:
                exact = " ".join(args.script.read_text(encoding="utf-8").split())
                if exact != " ".join(" ".join(r["text"].split()) for r in records):
                    raise ValueError("The supplied script differs from the timed takes.")
            cues = [c for r in records for c in fit_phrases(r["text"], float(r["start"]), float(r["end"]))]
        elif args.script and args.duration:
            cues = list(fit_phrases(args.script.read_text(encoding="utf-8-sig"), 0, args.duration))
        else:
            raise ValueError("Supply SCRIPT --duration SECONDS, or --timings timings.json.")
        if not cues:
            raise ValueError("No subtitles were supplied.")
        write_subtitles(cues, args.output)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        p.exit(1, f"captions: {exc}\n")


if __name__ == "__main__":
    main()
