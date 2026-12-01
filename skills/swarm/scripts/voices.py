#!/usr/bin/env python3
"""Perform a dialogue locally with Qwen3-TTS CustomVoice, then time each take."""
import argparse
import json
import math
import os
from pathlib import Path
import platform
import sys
import tempfile
import wave

MLX_MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-6bit"
TORCH_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"


def speech_engine(backend, model_id):
    import numpy as np

    if backend == "mlx":
        import mlx.core as mx
        from mlx_audio.tts.utils import load_model

        model = load_model(model_id or MLX_MODEL)

        def speak(text, speaker, language, direction, seed):
            mx.random.seed(seed)
            parts = list(model.generate_custom_voice(text=text, speaker=speaker, language=language,
                                                     instruct=direction))
            if not parts:
                raise ValueError("The voice model produced no audio.")
            return np.concatenate([np.asarray(p.audio).reshape(-1) for p in parts]), parts[0].sample_rate
    else:
        import torch
        from qwen_tts import Qwen3TTSModel

        device = "cuda:0" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if device != "cpu" and torch.cuda.is_bf16_supported() else torch.float32
        model = Qwen3TTSModel.from_pretrained(model_id or TORCH_MODEL, device_map=device,
                                              dtype=dtype, attn_implementation="eager")

        def speak(text, speaker, language, direction, seed):
            torch.manual_seed(seed)
            audio, rate = model.generate_custom_voice(text=text, speaker=speaker,
                                                       language=language, instruct=direction)
            return np.asarray(audio[0]).reshape(-1), rate
    return speak


def trim_take(audio, rate):
    import numpy as np

    if not np.isfinite(audio).all() or not audio.size:
        raise ValueError("Invalid take from the speech model.")
    peak = np.max(np.abs(audio))
    active = np.flatnonzero(np.abs(audio) > max(0.0015, peak * 0.012))
    if not active.size:
        raise ValueError("The speech model returned a silent take.")
    pad = round(rate * 0.055)
    audio = audio[max(0, active[0]-pad):min(len(audio), active[-1]+pad+1)].copy()
    # Short fades prevent clicks at take boundaries while preserving the performance.
    n = min(len(audio) // 2, max(1, round(rate * 0.005)))
    if n:
        audio[:n] *= np.linspace(0, 1, n)
        audio[-n:] *= np.linspace(1, 0, n)
    return audio


def perform(args):
    import numpy as np

    cast = json.loads(args.cast.read_text(encoding="utf-8"))
    dialogue = json.loads(args.dialogue.read_text(encoding="utf-8"))
    lines = dialogue["lines"]
    if not lines:
        raise ValueError("Supply at least one line of dialogue.")
    if args.output.resolve() == args.timings.resolve():
        raise ValueError("Choose separate audio and timing files.")
    entries = []
    for line in lines:
        role = line["speaker"]
        profile = cast["voices"][role]
        text = line["text"].strip()
        if not text:
            raise ValueError(f"Empty dialogue line for {role}.")
        pause = float(line.get("pause_after", 0.25))
        if not math.isfinite(pause) or not 0 <= pause <= 60:
            raise ValueError("pause_after must be between 0 and 60 seconds.")
        direction = " ".join(part for part in (profile.get("direction", ""), line.get("direction", "")) if part)
        entries.append((role, text, profile["preset"], profile.get("language", "English"), direction, pause))
    backend = args.backend
    if backend == "auto":
        backend = "mlx" if platform.system() == "Darwin" and platform.machine() == "arm64" else "torch"
    speak = speech_engine(backend, args.model)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.timings.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    total = 0
    sample_rate = None
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp, tempfile.TemporaryDirectory(dir=args.timings.parent) as meta:
        preview = Path(tmp) / "voice.wav"
        with wave.open(str(preview), "wb") as out:
            for i, (role, text, preset, language, direction, pause) in enumerate(entries):
                print(f"Recording take {i+1}/{len(entries)} ({role}, {preset})", file=sys.stderr, flush=True)
                raw, rate = speak(text, preset, language, direction, args.seed + i)
                rate = int(rate)
                take = trim_take(raw, rate)
                if sample_rate is None:
                    sample_rate = rate
                    out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                    total = round(0.35 * rate)
                    out.writeframesraw(bytes(2 * total))
                if rate != sample_rate:
                    raise ValueError("The model changed sample rate between takes.")
                start = total / rate
                out.writeframesraw(np.rint(np.clip(take, -1, 1) * 31500).astype("<i2").tobytes())
                total += len(take)
                rows.append(dict(speaker=role, preset=preset, text=text, direction=direction,
                                 start=round(start, 6), end=round(total / rate, 6)))
                gap = round(rate * pause)
                out.writeframesraw(bytes(2 * gap))
                total += gap
        timing = Path(meta) / "timings.json"
        timing.write_text(json.dumps(dict(sample_rate=sample_rate, duration=total/sample_rate,
                                         lines=rows), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(preview, args.output)
        os.replace(timing, args.timings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cast", type=Path, required=True)
    parser.add_argument("--dialogue", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timings", type=Path, required=True)
    parser.add_argument("--backend", choices=["auto", "mlx", "torch"], default="auto")
    local_model = Path.cwd() / ".framefield" / "voice-model"
    default_model = os.environ.get("FRAMEFIELD_VOICE_MODEL") or (str(local_model) if local_model.is_dir() else None)
    parser.add_argument("--model", default=default_model, help="Local model directory or compatible 1.7B CustomVoice model ID")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    try:
        perform(args)
    except (ImportError, ValueError, KeyError, OSError, RuntimeError, TypeError) as exc:
        parser.exit(1, f"Voice production failed: {exc}\nSee references/voices.md for backend setup.\n")


if __name__ == "__main__":
    main()
