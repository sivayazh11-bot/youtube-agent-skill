---
name: token-saver
description: >-
  Set up graphify so Claude Code spends fewer tokens: installs the graphify CLI, builds a code
  graph of the project (no LLM cost), and wires hooks and CLAUDE.md rules so Claude queries the
  graph before reading or grepping whole files, then measures the saving. Use when someone drops
  this skill in and says "set it up", "set this up for me", "install this", "reduce tokens",
  "save tokens", "my context fills up too fast", "set up graphify", or asks to make Claude cheaper
  or faster on a big codebase. Also use to check or repair an existing graphify setup.
---

# token-saver

Do the whole setup yourself. The user asked you to set it up; don't hand them a list of
commands. `S` below is the `scripts/` folder next to this file.

## 1. Set up

Run from the project the user is working in (their current folder, or the folders they name):

```bash
sh "$S/setup.sh"                 # this project
sh "$S/setup.sh" ~/code/app ~/code/api   # several projects
sh "$S/setup.sh" --git-hook      # also rebuild the graph on every git commit/checkout
```

It does, in order, and is safe to run again:
1. Finds Python 3.11.5–3.14 and installs the `graphifyy` package (double y, the official one)
   with uv, else pipx, else installs uv with `pip --user` first.
2. `graphify install`: the `/graphify` skill for every project.
3. Per project, `graphify install --project`: the graphify skill, `PreToolUse` hooks that point
   Read/Grep/Glob at the graph, and CLAUDE.md rules ("query the graph first").
4. Adds `graphify-out/` to `.gitignore` and a `SessionStart` hook that rebuilds the graph
   when a session starts (seconds; does nothing on machines without graphify).
5. Builds the first graph with `graphify update .` (AST only, no API key, no LLM cost).

If it stops with a missing Python, tell the user which version to install and stop. If the
install fails on the network, report the proxy or registry error as printed. Never run it on a
home folder or `/`; it refuses.

**Windows without a POSIX shell:** do the same by hand in PowerShell:
`uv tool install graphifyy` (or `pipx install graphifyy`), `graphify install`, then in the
project `graphify install --project`, add `graphify-out/` to `.gitignore`, run
`python scripts/add_startup_hook.py .claude/settings.json`, and `graphify update .`.

## 2. Prove it works

```bash
graphify query "<a real question about this codebase>"
python3 "$S/measure.py" "<the same question>" .
```

Pick a question that fits the project (how a main feature works, where something is
configured). Report the measured numbers, not a promised percentage. Typical: a scoped answer
is a third to half the size of the files it points to; `graphify section "<heading>"` returns
one Markdown section instead of the whole document.

## 3. Tell the user, in four lines

- what was installed and where (CLI path, projects set up, node counts),
- the measured saving on their question,
- **restart Claude Code** (or open a new session) so the hooks load,
- `graphify-out/` is ignored by git and rebuilds itself; commit `.claude/`, `CLAUDE.md` and
  `.gitignore` if they want teammates to get the same setup (ask before committing).

## Check or repair

`sh "$S/setup.sh" --check` reports Python, uv/pipx, graphify version, and per project whether
the graph and hooks exist. Re-running `setup.sh` repairs a partial setup.

## Notes

- Docs, PDFs and images get only structural nodes from `graphify update`. A semantic pass over
  them (`/graphify .` in the assistant) uses the model and costs tokens once; offer it only if
  the project is mostly documents.
- Very large repos (20k+ nodes) still build in seconds to a minute; `graph.html` switches to a
  community view above 5,000 nodes.
- Uninstall: `graphify uninstall` (add `--purge` to delete `graphify-out/`).
