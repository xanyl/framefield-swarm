# Supplied scripts and subtitle timing

With spoken dialogue, use the measured start and end of each generated phrase. The local voice tool writes `timings.json` with a `lines` array. Each entry contains the exact `text` and `start` and `end` in movie seconds. For an existing recording, supply matching line timings or an SRT from its editor. To verify wording against a text file, add the same plain-text script as a positional argument to the command below.

```sh
python3 scripts/captions.py --timings timings.json -o subtitles.srt
```

For a text-led film with no recorded dialogue, put the supplied words in `script.txt`. Line breaks and sentence punctuation suggest cue boundaries. The following command budgets reading time by text length across a nine-second timeline. Timings made this way are approximate.

```sh
python3 scripts/captions.py script.txt --duration 9 -o subtitles.srt
```

Set `"captions": "subtitles.srt"` in project.json. The renderer places readable caption boxes inside the lower safe area and draws each cue through scene cuts. Deliver the same SRT as an editable sidecar. For scripts that need a wider character set, set `FRAMEFIELD_CAPTION_FONT` to a suitable local font file. The default Pillow font covers the Latin sample text.
