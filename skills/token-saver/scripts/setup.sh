#!/bin/sh
# token-saver: install graphify and wire it into Claude Code so Claude queries a code graph
# instead of reading whole files.
#   sh setup.sh                      install graphify + set up the current project
#   sh setup.sh DIR [DIR ...]        set up these projects
#   sh setup.sh --check              report what is installed, change nothing
# Options: --git-hook   also rebuild the graph on every commit/checkout (graphify hook install)
#          --no-user    skip the user-level skill install (~/.claude/skills/graphify)
# Env: GRAPHIFY_SPEC (default graphifyy) — the package to install, e.g. "graphifyy==0.9.120".
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
SPEC=${GRAPHIFY_SPEC:-graphifyy}
GITHOOK=0; USER_INSTALL=1; CHECK=0; DIRS=""
for a in "$@"; do
  case "$a" in
    --git-hook) GITHOOK=1 ;;
    --no-user) USER_INSTALL=0 ;;
    --check) CHECK=1 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) DIRS="$DIRS
$a" ;;
  esac
done
[ -n "$DIRS" ] || DIRS=$(pwd)
export PATH="$HOME/.local/bin:$PATH"
ok() { echo "✓ $*"; }; warn() { echo "! $*"; }; fail() { echo "✗ $*"; exit 1; }

# 1. Python 3.11.5–3.14 (graphify's range)
PY=""
for p in python3.13 python3.12 python3.14 python3.11 python3; do
  command -v $p >/dev/null 2>&1 || continue
  if $p -c 'import sys; v=sys.version_info[:3]; sys.exit(0 if (3,11,5)<=v<(3,15) else 1)' 2>/dev/null; then PY=$p; break; fi
done

if [ $CHECK = 1 ]; then
  echo "python: ${PY:-none in 3.11.5–3.14}"; echo "uv: $(command -v uv || echo no)"; echo "pipx: $(command -v pipx || echo no)"
  echo "graphify: $(graphify --version 2>/dev/null || echo not installed)"
  echo "$DIRS" | while IFS= read -r d; do [ -n "$d" ] || continue
    printf '%s: graph=%s hooks=%s\n' "$d" "$([ -f "$d/graphify-out/graph.json" ] && echo yes || echo no)" \
      "$(grep -q 'graphify hook-guard' "$d/.claude/settings.json" 2>/dev/null && echo yes || echo no)"; done
  exit 0
fi

# 2. Install the CLI: uv > pipx > pip --user. Already installed: upgrade quietly.
if command -v graphify >/dev/null 2>&1; then
  ok "graphify $(graphify --version 2>/dev/null | awk '{print $NF}') already installed"
else
  if command -v uv >/dev/null 2>&1; then uv tool install --quiet "$SPEC" ${PY:+--python "$PY"}
  elif command -v pipx >/dev/null 2>&1; then pipx install --quiet "$SPEC" ${PY:+--python "$PY"}
  elif [ -n "$PY" ]; then
    warn "uv and pipx not found: installing uv for this user (pip --user), then graphify"
    $PY -m pip install --user --quiet uv 2>/dev/null || $PY -m pip install --user --quiet --break-system-packages uv
    uv tool install --quiet "$SPEC" --python "$PY"
  else
    fail "graphify needs Python 3.11.5–3.14 (found: $(python3 --version 2>&1)). Install one, then run this again."
  fi
  command -v graphify >/dev/null 2>&1 || fail "graphify installed but not on PATH: add ~/.local/bin to PATH (uv tool update-shell)"
  ok "graphify $(graphify --version | awk '{print $NF}') installed at $(command -v graphify)"
fi

# 3. User-level skill (so /graphify works in every project)
if [ $USER_INSTALL = 1 ]; then graphify install >/dev/null 2>&1 && ok "skill installed in ~/.claude/skills/graphify"; fi

# 4. Each project: skill + hooks + CLAUDE.md rules, ignore outputs, rebuild hook, first graph
echo "$DIRS" | while IFS= read -r d; do
  [ -n "$d" ] || continue
  [ -d "$d" ] || { warn "$d: not a folder, skipped"; continue; }
  d=$(cd "$d" && pwd)
  case "$d" in "$HOME"|/) warn "$d: refusing to graph a home or root folder; pass a project folder"; continue ;; esac
  (
    cd "$d"
    graphify install --project >/dev/null 2>&1
    grep -qx 'graphify-out/' .gitignore 2>/dev/null || { [ -s .gitignore ] && [ -n "$(tail -c1 .gitignore)" ] && echo >> .gitignore; echo 'graphify-out/' >> .gitignore; }
    "${PY:-python3}" "$HERE/add_startup_hook.py" .claude/settings.json
    if [ $GITHOOK = 1 ] && [ -d .git ]; then graphify hook install >/dev/null 2>&1 && echo "  git hooks: rebuild on commit/checkout"; fi
    start=$(date +%s)
    graphify update . >/dev/null 2>&1 || graphify update . --force >/dev/null 2>&1 || true
    if [ -f graphify-out/graph.json ]; then
      n=$("${PY:-python3}" -c 'import json,sys;g=json.load(open("graphify-out/graph.json"));print(len(g.get("nodes",[])))' 2>/dev/null || echo "?")
      ok "$d: graph built ($n nodes, $(( $(date +%s) - start ))s), hooks + CLAUDE.md rules installed"
    else
      warn "$d: hooks installed, but no code graph was built (no supported source files?)"
    fi
  )
done
echo
echo "Restart Claude Code (or open a new session) so the hooks load. Then try:"
echo "  graphify query \"<a question about the code>\"     graphify section \"<a Markdown heading>\""
echo "Measure the saving: python3 $HERE/measure.py \"<question>\" [project dir]"
