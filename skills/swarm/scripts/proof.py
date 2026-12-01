#!/usr/bin/env python3
"""Make a timestamped contact sheet from a finished movie using FFmpeg and Pillow."""
import argparse
import io
import json
import math
import os
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def run(tool, *args):
    cmd = [os.environ.get(tool.upper(), tool), "-v", "error", *map(str, args)]
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout


def make_sheet(movie, output, count):
    meta = json.loads(run("ffprobe", "-select_streams", "v:0", "-show_entries",
                          "stream=duration,avg_frame_rate,width,height", "-of", "json", movie))
    video = meta["streams"][0]
    numerator, denominator = map(int, video["avg_frame_rate"].split("/"))
    frame_time = denominator / numerator
    end = max(0, float(video["duration"]) - frame_time)
    columns = min(3, count)
    rows = math.ceil(count / columns)
    w, h = (220, 366) if video["height"] > video["width"] else (320, 225)
    sheet = Image.new("RGB", (w * columns, h * rows), "#181b1f")
    ink = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=16)
    for i in range(count):
        t = end * i / max(1, count - 1)
        picture = run("ffmpeg", "-i", movie, "-ss", f"{t:.8f}", "-frames:v", "1",
                      "-vf", f"scale={w-16}:{h-38}:force_original_aspect_ratio=decrease",
                      "-f", "image2pipe", "-vcodec", "png", "-")
        with Image.open(io.BytesIO(picture)) as src:
            thumb = ImageOps.contain(src.convert("RGB"), (w - 16, h - 38))
        x, y = i % columns * w, i // columns * h
        sheet.paste(thumb, (x + (w - thumb.width) // 2, y + 6))
        ink.text((x + 10, y + h - 29), f"{t:05.2f} s", font=font, fill="#d6d6d4")
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, "PNG")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, default=9, choices=range(2, 25), metavar="2..24")
    args = parser.parse_args()
    try:
        if args.movie.resolve() == args.output.resolve():
            raise ValueError("Choose a separate PNG output path.")
        make_sheet(args.movie, args.output, args.count)
    except (OSError, ValueError, ZeroDivisionError, KeyError, IndexError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Could not make contact sheet: {exc}\n")


if __name__ == "__main__":
    main()
