---
name: yt-autopilot
description: >-
  Run a YouTube channel from idea to upload with no stops: find what works in the niche, pick
  the idea, research and fact-check, write and score the script, strip AI tells, voice it and
  check the voice with Whisper, make the visuals in a Lemo-Opuscar film style (or edit the
  user's own footage), package title, thumbnail, description, chapters and captions, run a hard
  quality gate, then upload private or scheduled. Use when the user says "autopilot", "make and
  upload a video about X", "run my channel", "next video", "weekly video", "from idea to
  YouTube", or schedules recurring videos. Orchestrates the other skills in this pack.
---

# yt-autopilot

You are the showrunner. Each stage hands to the best skill for it, writes its files into one
run folder, and records its check in `state.json`. Nothing uploads until `gate.py` passes.
Autopilot means **you do not stop to ask between stages**; it does not mean skipping checks.

## Settings (read first, write once)

`~/.claude/youtube/autopilot.json`. If missing, ask once in a single message, then save it:

```json
{
  "niche": "home appliances explained", "audience": "renters, 25-40, not handy",
  "language": "en", "format": "film",
  "style": "exploded-teardown", "voice": "af_bella", "length_s": [90, 240],
  "cadence": "weekly", "publish_slots": ["Tue 15:00 America/New_York"],
  "autopublish": false, "containsSyntheticMedia": false,
  "categoryId": "28", "madeForKids": false, "playlistId": null,
  "review_before_upload": false
}
```

- `format`: `film` (made in code with Lemo-Opuscar, no camera; the default for full autopilot),
  `talking-head` (the user drops raw footage into `<run>/footage/`), or `shorts` (9:16, <= 60 s).
- `style`: a Lemo-Opuscar slug; pick 2-3 that fit the niche the first time and let the user
  choose. Avoid styles marked ✦ unless they have an image generator.
- `autopublish: false` uploads private (or scheduled-private) so the user flips it public.
  `true` uploads with `publishAt` at the next free slot.
- Also read `~/.claude/youtube/voice.md` (copy `templates/voice.md` if missing).

## The run folder

`./autopilot/<yyyy-mm-dd>-<slug>/`:

```
state.json        stage, settings snapshot, checks, upload record
idea/             candidates.json, outliers.md, pick.md
research/         notes.md, sources.md (every number and claim with a URL)
script/           script.md, hooks.txt, hookscore.txt, narration.json (lines for TTS)
film/             the Lemo-Opuscar project (or edit/ for talking-head)
package/          metadata.json, thumb.jpg, title-lint.txt, chapters.txt
```

Update `state.json` `"stage"` after each stage so a crashed run resumes where it stopped.
Record each check as `{"pass": true|false, "detail": "..."}` under `"checks"`.

## Stages

| # | Stage | Skill / tool (best in its sector) | Output | Check recorded |
|---|---|---|---|---|
| 1 | Idea | `/virality`: `collect.py` then `swipe.py --min 2.0` (outliers by each channel's own median). `/yt-plan` for the calendar slot | `idea/pick.md`: one idea, the outlier it learns from, why | - |
| 2 | Research | web search; primary sources first | `research/sources.md` | `facts` |
| 3 | Script | `/yt-script` (long-form retention beats) or `/virality` (shorts). Hooks through `virality/tools/hookscore.py` (26 formulas, calibrated panel) | `script/script.md`, best hook | `hook` (verdict not WEAK) |
| 4 | Humanize | `/humanizer` on script and description, then `virality/tools/humanize.py` for invisible chars and em dashes | clean script | `humanized` |
| 5 | Voice | Lemo-Opuscar `core/tts/tts.py` (Kokoro, offline) or `tts_zh.py` (edge-tts); then **Whisper**: `core/tts/asr_check.py narration.json voices/` | `film/voices/*.wav`, `words.json` | `asr` (every line) |
| 6 | Visuals | `/lemo-opuscar` in the chosen style: TREATMENT.md, style frames, render, `readcheck.mjs`, `mux.sh` to -14 LUFS. Talking-head: `/edit` (deadspace, captions with faster-whisper, -14 LUFS) | `film/out/final.mp4`, `.srt` | `readcheck` (skip for talking-head) |
| 7 | Package | `/yt-package` `title.py --title --thumb`; thumbnail as a 1280x720 still from the film (`core/render/still.mjs` at the strongest frame plus 2-4 words); `/yt-seo` description; `/yt-chapters` `chapters.py` on the `.srt` | `package/metadata.json`, `thumb.jpg` | `title_lint` |
| 8 | Gate | `python3 gate.py <run> --record` | PASS/FAIL table | `gate` |
| 9 | Upload | `/yt-upload` `upload.py upload package/metadata.json` | `package/upload.json` | - |
| 10 | After | 48 h later: `/yt-retention` on the export, `/yt-shorts` to cut Shorts from the film, `/yt-comment` triage | notes into next run's brief | - |

Paths: the pack's skills sit side by side, so from this folder `../virality/tools/`,
`../yt-upload/upload.py`, `../yt-package/title.py`, `../yt-chapters/chapters.py`. The Lemo
library is wherever `/lemo-opuscar`'s `setup.sh` printed `LIB=`.

## Rules

1. **A failed check is fixed, not waived.** Rewrite the hook, re-voice the line Whisper
   misheard (add an `asr` field only for names Whisper can't spell), re-render, re-mux. Three
   failed attempts at the same check: stop and tell the user what is blocked.
2. **Never invent a number, quote, study or result.** Every figure in the script has a line
   in `research/sources.md`. No source: cut the claim.
3. **Copy the pattern of a winner, never its content.** Credit the outliers you learned from in
   `idea/pick.md`.
4. **No em dashes, no AI tells** in anything that ships (title, description, script, captions).
5. **Upload private or scheduled** unless `autopublish` is true. Never public-on-upload for a
   first run with a new style.
6. **Lemo-Opuscar rules hold inside stage 6**: its `AGENTS.md` workflow, treatment before demo,
   no LemoLab watermark on the user's film, don't edit `core/` or `styles/`.
7. With `review_before_upload: true`, stop after the gate, show the gate table, thumbnail and
   title, and wait. Otherwise go straight to upload.
8. Report at the end in five lines: title, link, privacy and publish time, gate summary, what
   the next run should change.

## Running it on a schedule

Each run needs Node, ffmpeg, Python, Chromium (Lemo renders) and the YouTube token on one
machine. On the user's computer: a scheduled task or `/loop 7d /yt-autopilot next video`. In a
cloud session, uploads need the token there too; otherwise stop at the gate and hand over the
run folder. A full film run takes roughly 30-90 minutes of machine time.

## Setup check (first run)

```bash
python3 ../yt-upload/upload.py check --help >/dev/null && echo upload-ok
sh "<lemo-opuscar skill>/scripts/setup.sh"            # library + missing tools
sh "<lemo-opuscar skill>/scripts/setup.sh" deps voice  # Kokoro + faster-whisper (Whisper check)
python3 ../edit/tools/probe.py --doctor                # only for talking-head
```
