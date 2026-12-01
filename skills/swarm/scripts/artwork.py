#!/usr/bin/env python3
"""Bake an SVG still or a Lottie timeline into local PNG artwork."""
import argparse
import math
import sys
import tempfile
from pathlib import Path


def convert_svg(source, dest, width):
    import cairosvg

    with tempfile.NamedTemporaryFile(dir=dest.parent, suffix=".png", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        cairosvg.svg2png(url=str(source), write_to=str(path), output_width=width)
        path.replace(dest)
    finally:
        path.unlink(missing_ok=True)


def convert_lottie(source, dest, fps):
    from rlottie_python import LottieAnimation

    if dest.exists():
        raise ValueError(f"Choose a new frame directory: {dest}")
    with tempfile.TemporaryDirectory(dir=dest.parent) as staging:
        frames = Path(staging) / "frames"
        frames.mkdir()
        with LottieAnimation.from_file(str(source.resolve())) as anim:
            native_fps = anim.lottie_animation_get_framerate()
            count = anim.lottie_animation_get_totalframe()
            if native_fps <= 0 or count <= 0:
                raise ValueError("The animation contains no frames.")
            for i in range(math.ceil(anim.lottie_animation_get_duration() * fps)):
                j = min(count - 1, int(i * native_fps / fps))
                anim.render_pillow_frame(frame_num=j).save(frames / f"{i:06}.png")
        frames.rename(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for name in ("svg", "lottie"):
        p = modes.add_parser(name)
        p.add_argument("source", type=Path)
        p.add_argument("dest", type=Path, help="New PNG file (svg) or new directory (lottie)")
        if name == "svg":
            p.add_argument("--width", type=int, help="Output width in pixels")
        else:
            p.add_argument("--fps", type=int, default=24, help="Project frame rate")
    args = parser.parse_args()
    try:
        if not args.source.is_file():
            raise ValueError(f"Missing artwork: {args.source}")
        if args.dest.exists():
            raise ValueError(f"Destination already exists: {args.dest}")
        args.dest.parent.mkdir(parents=True, exist_ok=True)
        if args.mode == "svg":
            if args.width is not None and args.width <= 0:
                raise ValueError("--width must be positive")
            convert_svg(args.source, args.dest, args.width)
        else:
            if args.fps <= 0:
                raise ValueError("--fps must be positive")
            convert_lottie(args.source, args.dest, args.fps)
        print(args.dest)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        dependency = "CairoSVG and native Cairo" if args.mode == "svg" else "rlottie-python"
        parser.exit(1, f"{args.mode} conversion failed: {exc}\nRequired converter: {dependency}\n")


if __name__ == "__main__":
    main()
