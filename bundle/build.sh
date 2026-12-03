#!/bin/sh
# Assemble the YouTube Autopilot skillset zip from the sibling skill repositories.
#   sh bundle/build.sh [SRC_ROOT] [OUT_DIR]
# SRC_ROOT holds the clones side by side: youtube-agent-skill, master-skills, humanizer, lemo-opuscar.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=${1:-$(cd "$HERE/../.." && pwd)}
OUT=${2:-$HERE/../dist}
NAME=youtube-autopilot-skillset
STAGE=$(mktemp -d)/$NAME
mkdir -p "$STAGE/skills" "$STAGE/templates" "$STAGE/LICENSES" "$OUT"

YT=$SRC/youtube-agent-skill/skills
# best in each sector (README.md explains each pick)
for s in yt-autopilot yt-upload token-saver yt-script yt-package yt-seo yt-chapters yt-edit yt-plan yt-retention yt-shorts yt-comment yt-audit; do
  cp -R "$YT/$s" "$STAGE/skills/"
done
cp -R "$SRC/master-skills/skills/virality" "$SRC/master-skills/skills/edit" "$STAGE/skills/"
mkdir -p "$STAGE/skills/humanizer"
cp "$SRC/humanizer/SKILL.md" "$SRC/humanizer/README.md" "$SRC/humanizer/LICENSE" "$STAGE/skills/humanizer/"
cp -R "$SRC/lemo-opuscar/plugin/skills/lemo-opuscar" "$STAGE/skills/"

cp "$SRC/youtube-agent-skill/templates/voice.md" "$STAGE/templates/voice.md"
cp "$HERE/autopilot.example.json" "$STAGE/templates/"
cp "$HERE/metadata.example.json" "$STAGE/templates/"
cp "$HERE/README.md" "$HERE/install.sh" "$STAGE/"
cp "$SRC/youtube-agent-skill/LICENSE"  "$STAGE/LICENSES/youtube-agent-skill-MIT.txt"
cp "$SRC/master-skills/LICENSE"        "$STAGE/LICENSES/master-skills-MIT.txt"
cp "$SRC/humanizer/LICENSE"            "$STAGE/LICENSES/humanizer-MIT.txt"
cp "$SRC/lemo-opuscar/LICENSE"         "$STAGE/LICENSES/lemo-opuscar-LICENSE.txt"

find "$STAGE" \( -name __pycache__ -o -name '*.pyc' -o -name .DS_Store \) -prune -exec rm -rf {} +
chmod +x "$STAGE/install.sh" "$STAGE"/skills/*/*.py "$STAGE"/skills/*/tools/*.py 2>/dev/null || true
rm -f "$OUT/$NAME.zip"
(cd "$(dirname "$STAGE")" && zip -qr -X "$OUT/$NAME.zip" "$NAME")
# standalone token-saver zip
TS=$(dirname "$STAGE")/token-saver-skill; mkdir -p "$TS"
cp -R "$YT/token-saver" "$TS/token-saver"; cp "$HERE/token-saver-README.md" "$TS/README.md"
cp "$SRC/youtube-agent-skill/LICENSE" "$TS/LICENSE"
rm -f "$OUT/token-saver-skill.zip"; (cd "$(dirname "$TS")" && zip -qr -X "$OUT/token-saver-skill.zip" token-saver-skill)
echo "✓ $OUT/token-saver-skill.zip ($(du -h "$OUT/token-saver-skill.zip" | cut -f1))"
echo "✓ $OUT/$NAME.zip ($(du -h "$OUT/$NAME.zip" | cut -f1), $(ls "$STAGE/skills" | wc -l | tr -d ' ') skills)"
