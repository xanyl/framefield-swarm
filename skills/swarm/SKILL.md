---
name: swarm
description: Direct and render vertical animated videos from a brief or supplied script. Use for a complete local animation pipeline with scene production, sound, automatic subtitles, and visual QA in Codex, Muse Code, Gemini CLI, or Claude Code.
license: MIT
---

# Framefield Swarm

A request such as `/swarm Make a short about a moth finding a light` asks for an actual playable video. Work in a fresh project directory and keep all deliverable assets there. Resolve bundled scripts relative to this SKILL.md. Run Python with Pillow installed and check the local tools with `python3 scripts/swarm.py doctor`.

1. Turn the brief into a shot list. Default to a 720 × 1280 canvas at 24 fps. Decide what changes on screen at each cut. Set a shared palette, type scale, and visual subject. When the user supplies a script, preserve its wording in the subtitles. Determine shot durations from the narration when present.
2. When the user requests a swarm and the host supports delegation, assign independent shots and audio to available workers in parallel. Give each the same canvas, timed beats, filenames and palette, and a distinct output file. The director owns the manifest and final assembly. A host with a single agent can write the same files and run the parallel scene renderer. Keep a scene in one module and place shared drawing code alongside it.
3. Author the scenes and soundtrack. Follow [the project contract](references/projects.md). Use [animation techniques and import recipes](references/animation.md) when the brief needs a rig, camera, drawn frames, SVG, Lottie, lip sync, or a scene from another animation tool. Use local source art and sound. For expressive dialogue, cast the speakers and give each line a playable direction using [the local voice workflow](references/voices.md). Derive cuts and captions from the finished takes. With a supplied script, use [the subtitle workflow](references/subtitles.md).
4. Run `python3 scripts/swarm.py pipeline /path/to/project.json --output /path/to/film.mp4 --jobs 3`. Inspect the generated proof image at a readable size. Play or sample audio and review captions at shot boundaries. Correct rendering, timing or layout issues in their source and repeat. Return the movie, editable project, and SRT for captioned projects. Publish externally when the user requests publication.

For repeatable terminal jobs, the bundled `scripts/automate.py` runs a brief through a director, shot workers and the local pipeline. The installed skill can also build bespoke scenes directly from the instructions above.

For the Windows station, prepare only the episode the owner selects. Use the station guide in the checkout at station/WINDOWS.md to prepare a review for 09:00 or 18:00 America/New_York. Give the owner the movie, review details and episode ID. The owner watches the final video and runs the interactive approval. Keep that approval step outside creative agents and scheduled jobs.
