# token-saver

A Claude Code skill that sets up [graphify](https://github.com/Graphify-Labs/graphify) for you, so
Claude spends fewer tokens. Claude asks a code graph a question and reads only the lines it points
to, instead of opening whole files.

## Install

Unzip, then either:

- **Ask Claude Code:** put the `token-saver` folder in `~/.claude/skills/` (or your project's
  `.claude/skills/`), open Claude Code in your project and say **"set up token-saver"**. Claude
  does the rest.
- **Or run it yourself:** `sh token-saver/scripts/setup.sh` from your project folder.

## What it does

1. Installs the `graphifyy` package (uv, else pipx, else it installs uv first). Needs Python 3.11.5–3.14.
2. Adds the `/graphify` skill for all projects.
3. In your project: hooks that point Claude's file reads and searches at the graph, CLAUDE.md
   rules ("query the graph first"), `graphify-out/` in `.gitignore`, and a hook that rebuilds
   the graph when a session starts.
4. Builds the first graph. Code parsing only: no API key, no LLM cost, seconds even on big repos.

Restart Claude Code afterwards so the hooks load.

## Measured

| Question | Graph answer | Files it points to | Saving |
|---|---|---|---|
| "how are dead spaces cut from a video" (master-skills, 381 nodes) | ~1,650 tokens | ~47,300 tokens | 97% |
| "how does the whisper speech check compare numbers" (lemo-opuscar, 21k nodes) | ~4,360 tokens | ~8,610 tokens | 50% |

Measure your own: `python3 token-saver/scripts/measure.py "<question>" .`

## Options

`setup.sh DIR DIR`: several projects · `--git-hook`: also rebuild on every commit ·
`--check`: report the setup, change nothing · `GRAPHIFY_SPEC=graphifyy==X.Y.Z`: pin a version.
Uninstall: `graphify uninstall --purge`.

MIT. graphify itself is Apache-2.0, by Graphify Labs.
