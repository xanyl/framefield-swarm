"""Copy beside project.json. Adjust the directory and rate to match the artwork."""
from pathlib import Path
from PIL import Image

FPS = 24
FRAMES = sorted((Path(__file__).parent / "frames").glob("*.png"))


def draw(frame, t, duration):
    if not FRAMES:
        raise ValueError("No PNG drawings found in the frames directory.")
    # The supplied sequence is zero-padded and has one file per exposure.
    index = min(round(t * FPS), len(FRAMES) - 1)
    with Image.open(FRAMES[index]) as source:
        art = source.convert("RGBA")
    art.thumbnail(frame.size, Image.Resampling.LANCZOS)
    position = ((frame.width - art.width) // 2, (frame.height - art.height) // 2)
    frame.paste(art, position, art)
