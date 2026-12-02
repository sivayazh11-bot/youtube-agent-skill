#!/bin/sh
# Install the YouTube Autopilot skillset into Claude Code.
#   sh install.sh            -> ~/.claude/skills (all projects)
#   sh install.sh project    -> ./.claude/skills (this project only)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
if [ "$1" = project ]; then DEST=$(pwd)/.claude/skills; else DEST=$HOME/.claude/skills; fi
mkdir -p "$DEST" "$HOME/.claude/youtube"
for d in "$HERE"/skills/*/; do
  n=$(basename "$d")
  [ -e "$DEST/$n" ] && { echo "  replacing $n"; rm -rf "$DEST/$n"; }
  cp -R "$d" "$DEST/$n"
done
[ -f "$HOME/.claude/youtube/voice.md" ] || cp "$HERE/templates/voice.md" "$HOME/.claude/youtube/voice.md"
[ -f "$HOME/.claude/youtube/autopilot.json" ] || cp "$HERE/templates/autopilot.example.json" "$HOME/.claude/youtube/autopilot.json"
echo "✓ $(ls "$HERE/skills" | wc -l | tr -d ' ') skills installed in $DEST"
echo "  next: edit ~/.claude/youtube/voice.md and autopilot.json, then in Claude Code: /yt-autopilot"
for t in python3 node ffmpeg git; do command -v $t >/dev/null || echo "  ! missing: $t"; done
