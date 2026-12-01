# Casting and directing dialogue

Use Qwen3-TTS **1.7B CustomVoice** for a consistent cast with line-level performance direction. The Radio Check sample uses the Serena and Ryan presets. The first speaker starts concerned and returns relieved after the second speaker answers. The sample's dialogue WAV, timing file and mouth cues are already rendered.

## Local setup for new takes

Use a separate Python 3.11 environment for speech. On Apple Silicon, install `mlx-audio==0.6.9` in that environment. The default MLX conversion downloads about 2.7 GB of weights on first use. Linux and Windows can use the upstream `qwen-tts` package with PyTorch. A compatible CUDA GPU is preferable for that backend. The published sample was synthesized on Apple Silicon using MLX. To use a previously downloaded model directory, pass `--model /path/to/model` to voices.py or `--voice-model /path/to/model` to automate.py. [Official model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice) · [MLX model files](https://huggingface.co/mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-6bit)

The unattended runner looks for the project's `.voice` environment and a model directory at `.framefield/voice-model`. You can also set `FRAMEFIELD_VOICE_PYTHON` and `FRAMEFIELD_VOICE_MODEL` or use the CLI options. When calling voices.py directly, run it with the voice environment's interpreter.

Define the cast separately from the lines. Each character has a stable preset, a language, and an optional general performance direction.

```json
{"voices":{
  "Beacon":{"preset":"Serena","language":"English","direction":"Intimate, close-mic radio operator."},
  "Relay":{"preset":"Ryan","language":"English","direction":"Steady, conversational delivery."}
}}
```

Write emotional changes into the line direction, and keep the spoken text exactly as it should sound. Set `pause_after` in seconds. For a beat of relief, give the actor an action such as letting their breath out after a tense wait. Write a reaction for the other character to answer.

```json
{"lines":[
  {"speaker":"Beacon","text":"Do you read me?","direction":"Ask quietly, holding back concern.","pause_after":0.4},
  {"speaker":"Relay","text":"Loud and clear.","direction":"Reassure a friend with a little warmth.","pause_after":0.6}
]}
```

Use the voice environment's Python for this command. The WAV is a clean, mono PCM performance. The JSON records measured phrase boundaries, speaker IDs, preset names and directions.

```sh
python scripts/voices.py --cast cast.json --dialogue dialogue.json --output voice.wav --timings timings.json
```

Audition names, emotional transitions and the final word of every line. A new `--seed` gives another performance. Adjust the direction or punctuation if the read needs another take. Generate SRT against the finished WAV with `python scripts/captions.py --timings timings.json -o subtitles.srt`. Keep the voice track clean for offline lip sync. Mix effects or music into a separate final WAV on the same timeline.
