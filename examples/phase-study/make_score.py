"""Regenerate the original nine-second electronic score with Python alone."""

import math
import struct
import wave
from pathlib import Path

RATE = 24000
DURATION = 9
TAU = 2 * math.pi


def render():
    track = [0.0] * (RATE * DURATION)

    def tone(start, length, hz, amp, kind):
        start_sample = round(start * RATE)
        end = min(round(length * RATE), len(track) - start_sample)
        for i in range(end):
            t = i / RATE
            if kind == "pluck":
                env = (1 - math.exp(-t * 160)) * math.exp(-4.7 * t)
                v = math.sin(TAU * hz * t) + 0.26 * math.sin(
                    TAU * 2.01 * hz * t
                ) * math.exp(-6 * t)
            elif kind == "kick":
                env = (1 - math.exp(-t * 180)) * math.exp(-10 * t)
                v = math.sin(TAU * (hz * t + 3.5 * (1 - math.exp(-30 * t))))
            else:
                env = min(1, t * 5) * math.exp(-1.15 * t) * min(1, (length - t) * 4)
                v = math.sin(TAU * hz * t) + 0.22 * math.sin(TAU * (hz * 1.501) * t)
            track[start_sample + i] += v * env * amp

    for j, pitch in enumerate((130.813, 146.832, 164.814)):
        start = 3 * j
        tone(start, 2.9, pitch, 0.14, "pad")
        pattern = (
            ((0, 2), (0.75, 3), (1.50, 2.5), (2.25, 3.75))
            if j == 0
            else (
                ((0, 2), (0.5, 2.5), (1, 3), (1.5, 2), (2, 2.5), (2.5, 3))
                if j == 1
                else (
                    (0, 2),
                    (0.375, 3),
                    (0.75, 4),
                    (1.125, 2.5),
                    (1.5, 3.75),
                    (2.25, 4),
                )
            )
        )
        for beat, multiple in pattern:
            tone(start + beat, 1.05, pitch * multiple, 0.19, "pluck")
        for beat in (0, 0.75, 1.5, 2.25):
            tone(start + beat, 0.35, 49, 0.22, "kick")
    data = bytearray()
    for i, s in enumerate(track):
        fade = min(1, (len(track) - 1 - i) / (0.27 * RATE))
        data.extend(struct.pack("<h", round(28500 * math.tanh(s * 1.4) * fade)))
    with wave.open(str(Path(__file__).with_name("score.wav")), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        f.writeframes(data)


if __name__ == "__main__":
    render()
