# Framefield Swarm

Make a vertical animated short from a brief or script. Cast distinct voices, direct each line, generate subtitles from the recorded takes, and render a checked MP4. The project includes a **/swarm** skill for Codex, Meta Muse Code, Gemini CLI and Claude Code, plus a standalone command for unattended jobs.

![Three frames from Radio Check, Night Shift and Phase Study](gallery/films.jpg)

| Watch the film | What to look for | Editable source |
| --- | --- | --- |
| [Radio Check · 7.6 s](https://github.com/xanyl/framefield-swarm/releases/download/v0.1.0/radio-check.mp4) | A concerned call, a reassuring reply, and a change of tone when the first speaker returns. Two local neural voices, mouth poses and timed captions. | [Cast, script, cues and shots](examples/radio-check/) |
| [Night Shift · 9 s](https://github.com/xanyl/framefield-swarm/releases/download/v0.1.0/night-shift.mp4) | A moth flies toward a desk lamp, pulls the chain and settles into the light. Three illustrated shots and an original foley track. | [Rig, shots and score](examples/night-shift/) |
| [Phase Study · 9 s](https://github.com/xanyl/framefield-swarm/releases/download/v0.1.0/phase-study.mp4) | A moving ring shifts phase and resolves into a knot. A kinetic geometry study with a synthesized score. | [Geometry, shots and score](examples/phase-study/) |

All three films are 720 × 1280 at 24 fps. The skill, local rendering, speech generation and subtitles require no paid API. Hosted AI assistants follow their own account terms. Use the script runner for offline projects or a local Ollama model for AI direction. Install dependencies and download any voice or language models once.

## Install the skill

Use Python 3.9+ and [FFmpeg](https://ffmpeg.org/download.html) 5.1+ with ffprobe, libx264 and AAC on your PATH. On macOS with Homebrew, run `brew install ffmpeg`. On Debian or Ubuntu, install `ffmpeg` and `python3-venv` using your package manager. Run the following from a terminal.

```sh
git clone https://github.com/xanyl/framefield-swarm.git
cd framefield-swarm
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r skills/swarm/requirements.txt
python install.py
python skills/swarm/scripts/swarm.py doctor
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1`. Start your assistant in a shell with this environment active, or give it the path to the environment's Python. Use `python install.py --project /path/to/project` for a project-specific install. An identical installation can be repeated. If a different skill already uses this name, the installer reports its location and preserves it.

| Host | Start a film |
| --- | --- |
| Codex desktop | Type `/swarm`, select **Swarm** from the picker, and add your brief. In the CLI or IDE, use `$swarm`. [Codex skills](https://learn.chatgpt.com/docs/build-skills) |
| Meta Muse Code | Enter `/swarm` followed by your brief. Check discovery with `muse skills inspect swarm`. [Muse Code skills](https://meta-models.github.io/muse-code-sdk/next/guides/extend/skills/) |
| Gemini CLI | Enter `/swarm` followed by your brief. The installer supplies a native TOML command that activates the skill. [Gemini custom commands](https://geminicli.com/docs/cli/custom-commands/) |
| Claude Code | Enter `/swarm` followed by your brief. The installer adds the skill to Claude's native skills directory. [Claude Code skills](https://code.claude.com/docs/en/skills) |
| Claude web or Cowork | Upload [swarm.zip](https://github.com/xanyl/framefield-swarm/releases/download/v0.1.0/swarm.zip) in **Customize → Skills**. Video rendering depends on Python, Pillow and FFmpeg being available in the execution environment. Local neural voice generation also needs the voice environment below. [Claude's upload guide](https://support.claude.com/en/articles/12512180-use-skills-in-claude) |

Try this creative brief in a new agent session.

> /swarm Make a 9:16 short about a lighthouse calling a ship in the fog. Give the keeper a worried voice and the captain a reassuring one. Use these exact lines for the dialogue and subtitles: “Can you see the light?” “I see you.” Deliver the MP4 and SRT.

The skill can direct custom drawings, articulated characters, a moving camera, music and mouth cues. Shot workers render locally in parallel. Hosts with agent delegation can also divide creative work by shot. [Scene contract](skills/swarm/references/projects.md) · [Animation and import recipes](skills/swarm/references/animation.md)

## Render a sample first

The voice recording and cue tracks are included. Run the following with the renderer environment active.

```sh
python skills/swarm/scripts/swarm.py pipeline examples/radio-check/project.json -o radio-check.mp4 --jobs 3
```

The command assembles shots in timeline order, burns in captions, muxes audio, decodes the complete movie and writes a timestamped PNG proof. Review the proof and play the mix before delivery. The original SRT stays editable. Replace `examples/radio-check/project.json` with either of the other manifests to rebuild its film.

## Automate a production

For unattended work, `automate.py` creates a new directory containing the storyboard, editable scene modules, project.json, film.mp4, and film.proof.png. Voiced projects also include the performance, line timings, and subtitles.srt. The unattended runner draws kinetic title cards using wave, ripple and orbit layouts. Use the interactive skill for bespoke illustrations like those in the gallery.

**From an existing recorded performance.** This runs locally with the base dependencies. The sample audio provides a quick end-to-end test.

```sh
python skills/swarm/scripts/automate.py --out my-first-film \
  --audio examples/radio-check/voice.wav --timings examples/radio-check/timings.json
```

**From a script.** Use one beat per line in script.txt. Add `--narrate` with a voice environment to perform it. Without narration or supplied audio, the runner budgets caption reading time across a silent film.

```sh
python skills/swarm/scripts/automate.py --script script.txt --out my-script-film
```

**From a brief.** Choose an available director with `--host ollama|codex|muse|gemini|claude`. The director plans the beats and shot writers run in parallel. With `--narrate`, it also writes and casts dialogue, or preserves your supplied `--script` verbatim. Each host needs its own CLI and normal authentication, except Ollama which uses a running server at `127.0.0.1:11434`. Download the model first using `ollama pull qwen2.5:1.5b` or choose another locally available instruction model.

```sh
python skills/swarm/scripts/automate.py --host ollama --model qwen2.5:1.5b \
  --brief "Two astronomers spot an unexpected signal. Three short lines, curious then delighted." \
  --narrate --voice-python .voice/bin/python --out first-contact
```

**Direct a particular cast.** Configure a separate Python 3.11 environment for new voice takes. On Apple Silicon the reference environment uses MLX Audio. For the upstream PyTorch backend use `qwen-tts` in place of MLX Audio. Keep the base renderer virtual environment active for the outer command.

```sh
python3.11 -m venv .voice
.voice/bin/python -m pip install "mlx-audio==0.6.9"
python skills/swarm/scripts/automate.py --cast examples/radio-check/cast.json \
  --dialogue examples/radio-check/dialogue.json --voice-python .voice/bin/python --out new-takes
```

Each voice gets a stable preset. Each line can specify emotion, pace and a pause before the next line. Qwen3-TTS 1.7B CustomVoice runs on the machine using downloaded weights. The gallery uses the 6-bit MLX conversion. The project ships the original generated performances. [Voice setup and direction](skills/swarm/references/voices.md) · [Official model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice)

To replay creative choices, pass `--storyboard my-first-film/storyboard.json` with the matching audio and timing files. For character lip sync, run Rhubarb on the clean voice before adding music. Radio Check includes generated mouth poses. After regenerating its voice and timings, run `python examples/radio-check/prepare.py --rhubarb /path/to/rhubarb` to rebuild those poses, the SRT, and the shot timings.

## Windows publishing station

Choose an episode, review the final render, then approve it for Instagram Professional, YouTube Shorts and TikTok. The Windows worker queues one approved episode per 9 AM or 6 PM Eastern slot and tracks the three receipts separately. [Windows setup and approval guide](station/WINDOWS.md)

## License

The original project code, example artwork, scripts, soundtracks, and rendered samples are available under the [MIT license](LICENSE). Model weights and optional tools follow their upstream licenses. Dependencies and model weights are distributed by their respective projects.
