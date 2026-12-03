# YouTube Autopilot skillset

Idea to uploaded YouTube video, one command: `/yt-autopilot`. About 50 skills across seven repositories
were reviewed and the best one per stage was kept (17 in all). The rest are listed at the bottom with the reason.

## Install

```bash
unzip youtube-autopilot-skillset.zip && cd youtube-autopilot-skillset
sh install.sh            # into ~/.claude/skills (or: sh install.sh project)
```

Then:
1. Fill in `~/.claude/youtube/voice.md` (or give Claude three of your videos and say "write my voice.md").
2. Fill in `~/.claude/youtube/autopilot.json` (niche, audience, style, publish slots).
3. One-time YouTube sign-in: see `skills/yt-upload/SKILL.md` (your own Google Cloud OAuth client, about 10 minutes).
4. In Claude Code: `/yt-autopilot next video` or `/yt-autopilot make a video about <topic>`.

Needs Python 3, Node 22+, ffmpeg and git. The Lemo-Opuscar skill downloads its style library and
voice models on first use (`setup.sh deps voice`).

## The pipeline and the pick for each stage

| Stage | Skill | Why this one |
|---|---|---|
| Orchestration | **yt-autopilot** (new) | Runs every stage in order, keeps `state.json` so a run resumes, records each check, and blocks upload behind `gate.py` |
| Idea | **virality** (master-skills) | Finds outliers by each creator's own median, not raw views. Superset of `yt-viral` with a better collector |
| Calendar | **yt-plan** | Fits the week to the hours you have |
| Script | **yt-script** + virality's **hookscore.py** | Long-form retention beats; hooks scored by the 26-formula panel calibrated on 74 real hooks |
| De-AI the writing | **humanizer** (v4) | The most complete AI-tell rewrite guide; virality's `humanize.py` adds the mechanical pass (invisible characters, em dashes) |
| Voice | **lemo-opuscar** `tts.py` / `tts_zh.py` | Kokoro offline or edge-tts, per-line files and durations |
| Voice check | **Whisper** via lemo's `asr_check.py` | Every narration line transcribed and compared word for word (numbers by value); word timestamps for captions |
| Visuals | **lemo-opuscar** | 99 film styles made in code, readability check on every on-screen text, master at -14 LUFS |
| Edit (own footage) | **edit** (master-skills) | Dead-space and filler cuts at word boundaries, faster-whisper captions in the safe zone, audio finish. Supersedes `yt-edit` |
| Title + thumbnail | **yt-package** | Lints title and thumbnail as one pairing (truncation, duplication, vagueness) |
| Description + SEO | **yt-seo** | Description and the three queries the video should win |
| Chapters | **yt-chapters** | Built from the transcript, validated against YouTube's chapter rules |
| Quality gate | **yt-autopilot/gate.py** (new) | Measures the file (codec, 720p+, loudness -14 LUFS, true peak), thumbnail, captions, metadata, chapters; refuses upload if any recorded check failed |
| Upload | **yt-upload** (new) | YouTube Data API v3 with your own OAuth: resumable upload, thumbnail, captions, playlist, scheduled publish. Stdlib only |
| Token saving | **token-saver** (new) | Installs graphify so Claude queries a code graph instead of reading whole files; measured 50-97% fewer tokens per question |
| After publish | **yt-retention**, **yt-shorts**, **yt-comment**, **yt-audit** | Where viewers left, Shorts cut from the video, comment replies, one channel fix |

`yt-edit` is included only because `yt-chapters` imports its transcript parser.

## What autopilot does and doesn't do

- It does not stop between stages. It stops only when a check fails three times or a setting is missing.
- Uploads are **private or scheduled** unless you set `"autopublish": true`.
- Google uploads from an unaudited API project are locked to private. Flip to public in YouTube
  Studio, or apply for the YouTube API audit.
- It never invents a number: every figure in a script needs a line in `research/sources.md`.
- The default daily API quota covers about six uploads.

## Left out

| Skill | Reason |
|---|---|
| yt-viral | Superseded by virality (same scoring, better collection) |
| build, replica-* | Building apps and websites, not videos |
| founder-*, whale sales skills | Business and sales testing; not part of making or shipping a video |

## Licences

MIT: youtube-agent-skill, master-skills, humanizer, the new skills. Lemo-Opuscar: code MIT,
docs CC BY-NC 4.0 (see `LICENSES/lemo-opuscar-LICENSE.txt`); the skill fetches the library from
its own repository.
