# Agent Writing Studio — documentation

**English** · [Tiếng Việt](index.vi.md)

A writing studio an AI agent runs for Vietnamese text, from blank page to delivery: build the context,
co-write with every machine-written sentence declared, critique per criterion, edit toward your own
voice, and review with provenance instead of a detector score.

| Start here | What it answers |
|---|---|
| [Guide — install and use](../GUIDE.md) | Install on Windows or macOS, pick your AI app, do the ten-minute first exercise, then walk one case through all five axes |
| [README](../README.md) | What the studio does, for whom, and its ethical limits |
| [Troubleshooting](troubleshooting.md) | Symptom → cause → fix, starting from `python studio.py doctor` |

| Reference | What it answers |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Why five skills plus genre data files, and which file is the source of truth for what |
| [`SCORING.md`](SCORING.md) | The signal score S and coverage C of the forensic axis, thresholds and report template |
| [`CITATION-TOOLS.md`](CITATION-TOOLS.md) | Citation-checking tools, their licences and API rate limits (copied from August 2026, not re-checked) |
| [`GENRES.md`](GENRES.md) | How to write a new genre profile |
| [`vi-text-format.md`](../shared/references/vi-text-format.md) | Which Vietnamese text standard applies to a piece, who must follow it, capitalisation, numbers and dates |
| [`commands.md`](commands.md) | The seven single-step commands and their order |
| [`samples/`](samples/README.md) | A synthetic sample case with the expected critique, checked offline by `doctor` |
| [`VISION.md`](VISION.md) | The owner's original vision: a 5-stage × 5-genre matrix, written before any code |

The reference pages are written in Vietnamese for now; the guide and README come in both languages.

## Not in this folder

`plans/` and `results/` are the studio's **working logs** (per-round specs, task lists, gate logs, raw
measurements). They live in the author's own records, outside the repository; `.gitignore` blocks both
names so they never reach the public repository. They record process, not usage — the conclusions worth
keeping were rewritten into the README, `ARCHITECTURE.md` and `SCORING.md`. When a page mentions an
"internal gate log" or "internal measurement log", it points there, deliberately without a link.
