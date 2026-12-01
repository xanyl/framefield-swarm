# An editable shot timeline

Keep project.json, scene modules, a mixed WAV and any local assets together. A minimal vertical film uses this manifest.

```json
{
  "version": 1,
  "width": 720,
  "height": 1280,
  "fps": 24,
  "scenes": [
    {"file": "approach.py", "duration": 2.5},
    {"file": "arrival.py", "duration": 3}
  ],
  "audio": "mix.wav",
  "captions": "subtitles.srt"
}
```

Omit optional audio or captions for projects that do not need them. Use even canvas dimensions. One second at 24 fps contains 24 drawings. Choose shot durations in whole frames for exact cuts. Shot time starts at zero. The full-movie SRT uses time from the start of the film.

Each scene exports `draw(frame, t, duration)`. Draw onto the supplied RGB Pillow image. The last sample is one frame before the cut. Compose the finished pose early enough for the audience to see it. For example, this scene sends a beacon up into the frame with a slow finish.

```python
from PIL import ImageDraw

def draw(frame, t, duration):
    w, h = frame.size
    p = min(1.0, t / (duration * 0.75))
    height = (1 - (1 - p) ** 3) * h * 0.35
    x, y = w * 0.5, h * 0.70 - height
    frame.paste("#151733", (0, 0, w, h))
    ImageDraw.Draw(frame).ellipse((x-44, y-44, x+44, y+44), fill="#ffa656")
```

Resolve assets from `Path(__file__).parent` so a project can render from any working directory. Each shot can run in its own process. Rely on local time and a seeded random generator for repeatable motion. The renderer executes scene modules as Python programs. Read unfamiliar source before rendering it.

Set dialogue above the score. Leave headroom in the final mix and time hits to the movie clock. The renderer fits the WAV to the movie duration. Check for a cut-off phrase before delivery. Rerun `scripts/swarm.py check film.mp4` on an exported file, or make another proof with `scripts/proof.py film.mp4 contact.png --count 12`.
