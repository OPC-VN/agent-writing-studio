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
| [`GENRES.md`](GENRES.md) | How to write a new genre profile |
| [`commands.md`](commands.md) | The seven single-step commands and their order |
| [`samples/`](samples/README.md) | A synthetic sample case with the expected critique, checked offline by `doctor` |

The reference pages are written in Vietnamese for now; the guide and README come in both languages.
