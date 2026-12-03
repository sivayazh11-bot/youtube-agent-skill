#!/usr/bin/env python3
"""Add a SessionStart hook that rebuilds graphify-out/ when a session starts (AST only, no LLM cost).
Idempotent; keeps every other setting. Does nothing harmful where graphify is not installed."""
import json, os, sys

p = sys.argv[1] if len(sys.argv) > 1 else ".claude/settings.json"
os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
try:
    s = json.load(open(p, encoding="utf-8"))
except (OSError, ValueError):
    s = {}
cmd = "command -v graphify >/dev/null 2>&1 && graphify update . >/dev/null 2>&1; true"
ss = s.setdefault("hooks", {}).setdefault("SessionStart", [])
if not any(h.get("command") == cmd for e in ss for h in e.get("hooks", [])):
    ss.append({"matcher": "startup|resume", "hooks": [{"type": "command", "command": cmd, "timeout": 120}]})
with open(p, "w", encoding="utf-8") as f:
    json.dump(s, f, indent=2)
    f.write("\n")
