---
name: yt-upload
description: >-
  Upload a finished video to the user's own YouTube channel through the YouTube Data API v3 with
  their own OAuth client: video, custom thumbnail, caption tracks, playlist, privacy and scheduled
  publish time. Validates the metadata first (title and description limits, tags, chapters,
  placeholders, made-for-kids declaration). Use when the user says "upload this to YouTube",
  "schedule this video", "publish it", "set the thumbnail", "add captions to the upload", or when
  /yt-autopilot reaches its upload stage. Does not edit, script or package; it ships what exists.
---

# yt-upload

Ships a finished, gated video to YouTube. One tool, Python 3 standard library:
`upload.py` next to this file (`U` below).

```bash
python3 "$U" auth --client ~/Downloads/client_secret.json   # once per machine (or --headless)
python3 "$U" check  <run>/package/metadata.json              # validate, no network
python3 "$U" upload <run>/package/metadata.json --dry-run    # show the exact API body
python3 "$U" upload <run>/package/metadata.json              # ship it
python3 "$U" status <VIDEO_ID>                               # processing and privacy state
```

## One-time setup (the user does this, you guide)

1. Google Cloud Console: create a project, enable **YouTube Data API v3**.
2. OAuth consent screen: External, add the user's Google account as a test user.
3. Credentials: create an **OAuth client ID** of type **Desktop app**, download the JSON to
   `~/.config/yt-upload/client_secret.json`.
4. `python3 upload.py auth` opens Google sign-in; the token is saved to
   `~/.config/yt-upload/token.json` (mode 600) and refreshed automatically after that.
   On a machine with no browser use `auth --headless` and paste the redirect URL back.

Tell the user plainly, before the first upload:
- **Unverified API projects upload as private only.** Google locks videos uploaded from an
  unaudited project to private. Fine for autopilot drafts; to publish from the API they apply for
  the YouTube API audit, or flip the video to public in YouTube Studio themselves.
- **Quota:** the default 10,000 units/day covers about six uploads (1,600 each) plus thumbnails
  and captions.
- **Custom thumbnails** need a phone-verified channel. A 403 on `thumbnails/set` means that.
- Never ask for their Google password, never paste tokens into chat, never commit
  `client_secret.json` or `token.json`.

## Metadata file

`<run>/package/metadata.json`, paths relative to it. The docstring in `upload.py` is the full
schema. Rules the tool enforces: title 1-100 chars, description <= 5000 bytes, no `<` or `>`,
tags <= 500 chars total, no `{{placeholder}}` left, `madeForKids` stated, chapters (if any)
start at 0:00, at least three, each >= 10 s. `publishAt` (ISO 8601 with zone) schedules the
release and forces `private` until then.

`containsSyntheticMedia`: set `true` when the video shows realistic altered or synthetic
content a viewer could mistake for real (a cloned real voice, realistic generated people or
events). Clearly stylised animation and plain TTS narration of an explainer usually do not need
it; when unsure, ask the user once and record their answer in `autopilot.json`.

## Defaults

- `privacyStatus: "private"` unless the user's settings say `autopublish: true`. With
  autopublish on, prefer a `publishAt` slot from their plan over instant `public`.
- `notifySubscribers: true` for long-form, `false` for re-uploads and fixes.
- After upload, `upload.json` beside the metadata holds the video id and URL. Record it in the
  run's `state.json` (`upload` key) and report the link.

Exit codes: 0 done, 1 API or network failure (message names it: quota, forbidden), 2 bad
metadata or missing files, 3 not signed in.
