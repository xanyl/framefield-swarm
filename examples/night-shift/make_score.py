"""Build the moth's original music-box score, wing foley and lamp click."""

import math
import random
import struct
import wave
from pathlib import Path

RATE = 24000
DURATION = 9
TAU = 2 * math.pi


def render():
    rng = random.Random(90210)
    track = [0.0] * (RATE * DURATION)

    def bell(start, hz, amp, length):
        offset = round(start * RATE)
        for i in range(min(round(length * RATE), len(track) - offset)):
            t = i / RATE
            env = (
                (1 - math.exp(-110 * t))
                * math.exp(-2.25 * t)
                * min(1, (length - t) * 8)
            )
            ring = math.sin(TAU * hz * t) + 0.36 * math.sin(
                TAU * 2.72 * hz * t
            ) * math.exp(-4 * t)
            track[offset + i] += amp * env * ring

    # The ticking pulse stops for the pull, then opens into the final chord.
    for start, hz, amp in (
        (0.12, 392, 0.15),
        (0.88, 523.25, 0.12),
        (1.63, 587.33, 0.12),
        (2.38, 523.25, 0.12),
        (3.12, 440, 0.15),
        (3.87, 392, 0.12),
        (4.60, 329.63, 0.1),
        (5.24, 523.25, 0.21),
        (5.25, 659.25, 0.13),
        (5.26, 783.99, 0.10),
        (6.28, 659.25, 0.12),
        (6.76, 587.33, 0.10),
        (7.32, 523.25, 0.14),
        (8.04, 392, 0.12),
        (8.12, 523.25, 0.11),
    ):
        bell(start, hz, amp, 1.7)
    for start, amp in (
        (0.03, 0.12),
        (0.78, 0.08),
        (1.53, 0.1),
        (2.28, 0.08),
        (3.03, 0.1),
        (3.78, 0.08),
        (4.90, 0.30),
        (5.02, 0.18),
        (5.22, 0.1),
    ):
        off = round(start * RATE)
        for n in range(round(0.052 * RATE)):
            t = n / RATE
            track[off + n] += (
                amp
                * math.exp(-110 * t)
                * (rng.uniform(-1, 1) + 0.25 * math.sin(TAU * 780 * t))
            )
    smoothed = 0
    for i in range(len(track)):
        t = i / RATE
        smoothed = 0.78 * smoothed + 0.22 * rng.uniform(-1, 1)
        flying = min(1, t * 3) * min(1, max(0, (8.35 - t) * 2))
        flutter = ((1 + math.cos(TAU * 3.8 * t)) * 0.5) ** 5
        track[i] += 0.062 * flying * flutter * smoothed
        if t > 5.22:
            track[i] += 0.024 * math.sin(TAU * 105 * t) * min(1, (t - 5.22) * 4)
    data = bytearray()
    for i, s in enumerate(track):
        fade = min(1, (len(track) - 1 - i) / (0.34 * RATE))
        data.extend(struct.pack("<h", round(31000 * math.tanh(1.65 * s) * fade)))
    with wave.open(str(Path(__file__).with_name("score.wav")), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        f.writeframes(data)


if __name__ == "__main__":
    render()
