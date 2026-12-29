# agent-writing-studio

Version 0.7.0 adds author-only, co-writing and AI drafting modes. See the [delivery guide](GUIDE.md#reviewed-delivery) for version-bound reviews, disclosure requirements and reader copies.

![agent-writing-studio](docs/media/banner.svg)

**English** · [Tiếng Việt](README.vi.md)

**An AI-agent writing studio for Vietnamese prose: from the blank page to an accepted delivery.**

**What it gives you:** Vietnamese texts that still sound like you — an agent that asks before it writes,
scores the draft against a rubric, edits toward your voice without touching facts, and declares which
sentences the machine wrote.

**Who it is for:** students and lecturers, writers and editors, content and communications teams who
write in Vietnamese and work with an AI agent (Claude Code, Codex or Antigravity).

**Three things you can ask:**

1. *"Help me write a 1,200-word argumentative essay on AI in schools."* → interview, an outline you
   approve, a draft, then a criterion-by-criterion critique.
2. *"Edit this blog post so it sounds like me — do not change any facts."* → edits toward your voice,
   each with a reason; facts and claim strength untouched.
3. *"Check this report for passages that look machine-written."* → an audit: each suspect passage, a
   counter-explanation and a question to verify — never a verdict.

[**Install**](GUIDE.md#install) · [**Use**](GUIDE.md#first-exercise-ten-minutes) ·
[**Website**](https://opc-vn.github.io/agent-writing-studio/) · [OpcOS ecosystem](ECOSYSTEM.md)

This repository is not an app. It has no buttons and runs on no server. It is **a set of instructions
for AI agents** (Claude Code, Codex, Antigravity) — folders of text files the agent reads and follows.
You install it as an agent plugin (or open the repository folder directly), then talk to the agent in
plain Vietnamese. The studio writes and reviews **Vietnamese**; this page is the English overview.

> **Terms first.** An *agent* is an AI assistant that can read files on your machine and run commands,
> not just chat. A *skill* is a folder with a `SKILL.md` telling the agent **when** to use it and **in
> which order** to work; the agent loads it when the situation matches. The repository is 9 skills (5
> axes in `skills/`, axis 5 holding 4 sub-skills), shared data, and 7 single-step commands.

New here? Read [`GUIDE.md`](GUIDE.md) — one case walked through all five axes.

## Get started in the OpcOS ecosystem

- **Integrated in OpcOS:** Follow OpcOS workspace rules; the working station resolves automatically via `python scripts/station_resolve.py root` and `workspace.station.json`, keeping all working data outside the repository.
- **Standalone (without OpcOS):** Ignore OpcOS integration and follow [GUIDE.md](GUIDE.md); runtime dependencies and station outputs stay self-contained under your own local station folder.

[User guide](GUIDE.md) · [Ecosystem role](ECOSYSTEM.md) · [Explore OpcOS](https://opc-os.one/)

---

## 1. What it does

Writing a decent piece takes five jobs, and four of them are **not typing**:

| Stage | Name in the repo | What actually happens |
|---|---|---|
| **1. Context** | `01-context-architect` | Interview until the brief, thesis, reader, grader and evidence are real. Anything still open → **stop, do not write**. |
| **2. Draft** | `02-cowriter` | An outline to the depth the genre asks for, **wait for your approval**, then prose — with a machine-written self-declaration of which sentences the machine wrote. |
| **3. Critique** | `03-critique` | Score each criterion separately against the genre rubric, look for fallacies and unsupported claims. **No total score** — a total hides the weak spot. |
| **4. Humanize** | `04-humanizer` | Edit toward the author's own voice. Never add or drop a fact, never change how strong a claim is. |
| **5. Audit** | `05-forensics` | Read the text, point at passages with signs of AI writing, each with a counter-explanation and a question to verify. |

The five stages are the **Y axis**, run in order. An exam essay and a novel chapter are not graded the
same way, so the genre-specific part lives on the **X axis**: each genre is **one data file** in
`shared/genres/`, not a separate skill. Ten genre profiles ship today (`essay`, `research`, `blog`,
`journalism`, `novel`, `administrative` are `full`; `commentary`, `thesis-proposal`, `internship-report`,
`teaching-initiative` are `partial` — only §5; axes 1–4 follow their `write_with` key). See [`docs/GENRES.md`](docs/GENRES.md).

Axis 5 routes to four sub-skills inside `skills/05-forensics/`: `05a-reading` (blind sentence
labelling), `05b-scoring` (S and C after the reading is locked), `05c-reporting` (Vietnamese report),
`05d-calibration` (reference corpus and false-positive rate).

**Do not use this repository** to accuse anyone of cheating, or to "beat AI detectors". Section 5 of
the Vietnamese README explains why both are hard limits, with the measurement behind them.

---

## 2. Install

The easiest path: paste the prompt from [`GUIDE.md`](GUIDE.md#copy-paste-prompts) into your
AI app and let the agent do the steps. Works on **Windows and macOS** (Linux should work, untested).

**Claude Code — install the plugin:**

```bash
claude plugin marketplace add OPC-VN/agent-writing-studio
claude plugin install agent-writing-studio@agent-writing-studio
```

The plugin carries the **whole repository tree** (skills, `/agent-writing-studio:*` commands, shared
data), so nothing is copied by hand. Codex, Antigravity, Claude Desktop: see [GUIDE — per AI app](GUIDE.md#per-ai-app).

**Clone to develop, or to run from a checkout:**

```bash
git clone https://github.com/OPC-VN/agent-writing-studio
cd agent-writing-studio
python studio.py doctor        # macOS: python3.12 studio.py doctor
```

`studio.py` needs Python 3.10 or newer and only the standard library. It has five subcommands:
`doctor` (check, change nothing) · `install` (create the data folder, **print** host registration
commands) · `update` (`git pull --ff-only`, refuses a dirty checkout) · `uninstall` (print removal
commands, never delete data) · `migrate` (rename the pre-0.4.0 `.work/` folder, see below). It never
edits host configuration itself.

Optional libraries add machine measurement and Word export — `pip install underthesea python-docx
pymupdf jsonschema pyyaml` — but the studio runs without them. Problems: [`docs/troubleshooting.md`](docs/troubleshooting.md).

---

## 3. Where your data lives

The five axes talk through **files**, never through chat memory. Each piece of writing has a **case
folder**. With no variable set, the **default workspace** is `workspaces/<case>/` inside the folder you
opened — for a clone that is `<repo>/workspace/`, ignored by Git. A plain user needs nothing else:
no environment variable, no extra folder.

Optional: keep data outside the clone (several machines or checkouts) in a **station** pointed to by
`WS_AGENT_WRITING_STUDIO` (the old name `WRITING_STUDIO_DATA` still works), then run `python studio.py install` to create `work/`, `out/`, `corpus/`:

```powershell
setx WS_AGENT_WRITING_STUDIO "$HOME\.writing"     # Windows — open a new terminal afterwards
```

```bash
export WS_AGENT_WRITING_STUDIO="$HOME/.writing"    # macOS/Linux — add to ~/.zshrc, open a new terminal
```

A personal **knowledge base** (voice profile, the author's own sample texts, reader personas) is also
optional: set `WRITING_STUDIO_KNOWLEDGE` to its root. Axis 1 only **points** into it from
`context.json`; nothing is copied into the repository. No variable set means no knowledge base — no
folder in your home directory is guessed.

### Upgrading from 0.3.x: `.work/` → `workspaces/`

Version 0.4.0 renamed the default workspace from `.work/` to `workspaces/`, like the sibling studios.
Nothing moves by itself and nothing is lost:

1. While only `.work/` exists, the studio keeps reading it; `doctor` reports `data WARN`.
2. `python studio.py migrate` shows the plan (dry run). `python studio.py migrate --yes` renames the
   folder in one step and writes a journal `workspaces/.studio-migrate.json`.
3. `python studio.py migrate --undo --yes` puts it back.
4. If **both** folders exist, `doctor` reports `FAIL` and `migrate` refuses — decide which to keep;
   see [`docs/troubleshooting.md`](docs/troubleshooting.md).

A station (any of the variables below) still wins over both folders — order: `--station` → `WS_AGENT_WRITING_STUDIO` → `WRITING_STUDIO_DATA` (old alias, still works) → the shared station resolved by `scripts/station_resolve.py root` → `workspaces/` in the repository. The old knowledge variable from before 0.3.0 is no
longer read — set `WRITING_STUDIO_KNOWLEDGE` (see [`CHANGELOG.md`](CHANGELOG.md)).

---

## 4. Commands

Seven single-step commands in `commands/`, namespaced `/agent-writing-studio:<command>` in Claude Code
(other hosts read the files directly). A command does **one step**; if the previous step's file is
missing it says which command produces it instead of re-running the chain.

| Command | Axis | Needs | Writes |
|---|---|---|---|
| `01-context` | Y1 | — | `context.json` |
| `02-draft` | Y2 | `context.json` | `draft.md` · `draft.meta.json` · `sentences.json` |
| `03-critique` | Y3 | `draft.md` · `sentences.json` | `critique.json` |
| `04-humanize` | Y4 | `draft.md` · `sentences.json` | `polished.md` · `polish.diff.json` · provenance sidecar when there is a self-declaration |
| `05-audit` | Y5 | text · `sentences.json` | `evidence.json` · `report.md` |
| `deliver-docx` | delivery | `polished.md` | `<name>.docx` + sidecar when allowed by the delivery mode |
| `list` | — | — | prints this table, read live from `commands/` |

Three hard gates: Y1 with open questions → stop, ask what was not asked yet; Y2 without an approved outline → no prose;
Y4 that added or dropped a fact → return the original.

Official letters, submissions, individual decisions, and meeting minutes can be exported to Word with a Decree 30 layout.

A checked Word delivery is issued only when every check passes; otherwise the command refuses. You can ask for a separate preview. A framed preview says “BẢN XEM TRƯỚC, CHƯA KIỂM” (preview, not checked) in its page footer. No trial has yet gone all the way from brief to checked delivery; see the known limits in [`CHANGELOG.md`](CHANGELOG.md).

---

## 5. Integrity, in one paragraph

The studio both **writes** (axes 2 and 4) and **audits provenance** (axis 5) with **the same catalogue
of tells**, so text that went through the studio scores `low_signal` under a blind audit *by
construction* — that is an identity, not evidence of human authorship. Integrity therefore depends on
**documented provenance** (`draft.meta.json`, `polished.provenance.json`), not on a detector score. Every reviewed delivery keeps a receipt in the case.
A missing sidecar is a process error only in `full` mode, which requires a copy beside the Word document.
Both `document-only` and `author-original` deliver just the Word document by design.
A missing sidecar is never evidence of authorship. No output is enough to discipline a person; every finding carries a
counter-explanation. `audit` requires `draft.meta.json`, `draft.md` and `sentences.json`; otherwise `blind`. Full discussion, numbers and sources: [README.vi.md §5](README.vi.md).

---

## 6. Repository map

```
agent-writing-studio/
├─ README.md / README.vi.md   this overview (English / Vietnamese, the Vietnamese one is fuller)
├─ GUIDE.md / GUIDE.vi.md     install, per-app notes, first exercise, one case through all five axes
├─ AGENTS.md                  canonical agent instructions; Codex and Antigravity read it directly,
│                             .claude/CLAUDE.md is the one-line pointer for Claude Code
├─ ECOSYSTEM.md               where this repo sits among the other OpcOS repositories
├─ CHANGELOG.md · CITATION.cff · LICENSE (MIT)
├─ NOTICE · provenance.json   third-party data and libraries, with licenses
├─ studio.py                  doctor · install · update · uninstall · migrate
├─ requirements-dev.txt       libraries for running the tests
├─ .claude-plugin/ .codex-plugin/  plugin manifests for Claude Code and Codex (one version)
├─ .mcp.json                  optional MarkItDown server (file → Markdown for axis 5)
├─ .github/                   CI (Windows + macOS) · CONTRIBUTING.md · issue templates
├─ skills/                    five axes, nine skills — the single source the plugin loads
├─ commands/                  seven single-step commands
├─ shared/                    genres · rules · schemas · scripts · writers (schema only)
├─ docs/                      every detailed document — index.md is the table of contents:
│                             ARCHITECTURE · SCORING · GENRES · VISION · commands · troubleshooting,
│                             samples/ (a synthetic case doctor checks offline), media/ (images),
│                             index.html + install/ + site.json (the GitHub Pages site)
└─ tests/                     structure, data shape, links, public-boundary gates;
                              fixtures/ holds the calibration manifest schema (samples are gitignored)
```

Tests are for people changing the repository (Python 3.10+; CI runs Windows and macOS on 3.10, 3.12,
3.13): `pip install -r requirements-dev.txt`, then `python -m pytest tests -q` and
`python -m unittest discover -s tests -t .` — both runners must agree. See [`tests/README.md`](tests/README.md).

---

## OpcOS ecosystem

agent-writing-studio is one studio of **OpcOS**, a shared ecosystem of agent plugins — teams that run a
department's work and studios that make one kind of product. It installs and runs **on its own** (standalone):
nothing in this repository needs OpcOS (the document-converter MCP in `.mcp.json` is optional: it needs a runtime path set as GUIDE describes). Installed together with OpcOS, it finds its station in the shared
workspace tree via `python scripts/station_resolve.py root` and team repositories hand it work with
`--out <project folder>`; the delivery lands in that folder with a `DELIVERY` line in its `PROJECT.md`
(a plain folder of your own gets only the `.docx`).
Role and handoffs: [`ECOSYSTEM.md`](ECOSYSTEM.md). Explore OpcOS: <https://opc-vn.github.io/opcos/>.

## 7. License and credits

MIT — see [`LICENSE`](LICENSE). The repo ships no third-party data; optional libraries are listed in
[`NOTICE`](NOTICE) and [`provenance.json`](provenance.json). How to cite: [`CITATION.cff`](CITATION.cff).

Project home: <https://github.com/OPC-VN/agent-writing-studio>. Non-binding request (not a license condition): if you build on or adapt this
project, please link back to it so readers can find the original.

## Author

**Nguyễn Quang Đức** — founder and CEO of KPIM and co-founder of COMPA Class; Data/AI practitioner and instructor in Vietnam.

Website: https://opc-os.one/ · GitHub: [OPC-VN](https://github.com/OPC-VN) · Contact: ducnguyen.ams@gmail.com
