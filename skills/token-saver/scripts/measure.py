#!/usr/bin/env python3
"""Estimate the token saving of one question: graph answer vs reading the files it points to.
    python3 measure.py "how does X work" [project dir]
Tokens are estimated as characters / 4."""
import os, re, subprocess, sys

if len(sys.argv) < 2:
    sys.exit(__doc__)
q = sys.argv[1]
root = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else ".")
r = subprocess.run(["graphify", "query", q], cwd=root, capture_output=True, text=True)
if r.returncode not in (0,):
    sys.exit(f"graphify query failed ({r.returncode}): {r.stderr.strip() or r.stdout.strip()}")
files = sorted({m for m in re.findall(r"\[src=([^ \]]+)", r.stdout) if m})
raw = sum(os.path.getsize(os.path.join(root, f)) for f in files if os.path.isfile(os.path.join(root, f)))
ans = len(r.stdout)
print(f"question:        {q}")
print(f"graph answer:    {ans:>8,} chars  ~{ans // 4:,} tokens")
print(f"files it names:  {raw:>8,} chars  ~{raw // 4:,} tokens  ({len(files)} files)")
if raw:
    print(f"saving:          {max(0, 100 - 100 * ans // raw)}%  (vs opening every file the answer points to)")
