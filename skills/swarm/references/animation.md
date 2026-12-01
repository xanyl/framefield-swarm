# Animation and interchange

## Motion and composition

Block a shot at its first pose, main action and settle. For a landing, let the body decelerate while a wing or antenna continues for a few frames. Reuse joint pivots in parent coordinates. Rotate articulated layers around their attachment points before placing them on the body. Compose camera movement around the subject's eye-line. Move a distant background by a smaller fraction of the pan to create depth. On a vertical frame, reserve room below the focal point for up to two caption lines.

For a pencil or ink look, draw a short pose sequence on twos (12 different drawings per second in a 24 fps movie). Hold each drawing for two exposures. Keep outlines locked during holds and move the camera on ones where appropriate. The repository's Night Shift project includes a procedural moth rig and a drawn environment. Phase Study demonstrates timing and graphic motion without characters.

## Reusing visual assets

Install the optional converter libraries only when a project needs them. The default renderer needs Pillow and FFmpeg.

- **SVG.** Install CairoSVG and its native Cairo library, then run `python3 scripts/artwork.py svg beacon.svg beacon.png --width 640`. Keep separately animated parts in separate files. Pre-render the parts once and transform the transparent PNGs during a shot. [CairoSVG documentation](https://cairosvg.org/documentation/)
- **Lottie.** Install `rlottie-python`, then run `python3 scripts/artwork.py lottie mark.json frames --fps 24`. Copy `assets/sequence_scene.py` next to the frames folder and add it to the manifest. Inspect masks, gradients and fonts on imported animations. [rlottie-python examples](https://github.com/laggykiller/rlottie-python/blob/master/docs/examples.md)
- **Motion Canvas, Manim, Remotion or Rive material.** Use the originating tool to export a transparent PNG sequence or a video. The included sequence scene consumes zero-padded PNGs. To turn an existing movie into similarly named frames, create a frames directory and run `ffmpeg -i shot.mp4 -vf fps=24 -start_number 0 frames/%06d.png`. Match the shot duration to the exported frame count divided by 24. The bridge starts with exported frames or video. Native project files need their original renderer. [Motion Canvas sequence exporter](https://motioncanvas.io/docs/rendering/image-sequence/) · [Manim output settings](https://docs.manim.community/en/stable/guides/configuration.html)

## Dialogue and mouth poses

Place a clean dialogue WAV beside the exact transcript. Use an isolated voice track for recognition and mix in the music afterward. Generate cues locally with `rhubarb -f json -d script.txt -o mouth.json voice.wav`. For non-English speech choose Rhubarb's `-r phonetic` recognizer. A cue is active at `start <= t < end`. Rest the mouth between cues. A, B, C, D, E and F cover the basic mouth set. Add G for teeth on lip, H for tongue, and X for rest. If a scene starts halfway through a sentence add the scene's movie offset to its local clock. The Radio Check sample includes editable cues and a working mouth rig. [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync)
