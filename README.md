# Studiolo

**A private AI assistant on your own computer: chat with local LLMs, run real calculations, analyze data, write Word, Excel and PowerPoint files, translate documents, read your screen and your papers. Offline.**

*English · [Italiano](README.it.md)*

> In the Italian Renaissance a *studiolo* was a small private room for study, lined with books.
> This app is the same idea: your documents and an AI that runs on your GPU, and nothing leaves the room.

A desktop chat app for **local** language models (gemma4 and anything else Ollama runs) on Linux, Windows and macOS.

> **Which model.** Studiolo works with any model Ollama can run (Qwen, Llama, Mistral, gemma…), or with LM Studio,
> llama.cpp, Jan, vLLM or another OpenAI-compatible server; pick it under the input box. "The model" in this README is
> the one you picked. **gemma4** is the recommended default and the memory and speed figures are measured with it.
> Tools (Python, notes, agent, web search) need a model that supports tool calling; reading images needs vision.
No account and no cloud: chats, memories and documents stay in the app folder, and the model runs on your GPU.

It started as a replacement for a chat client that crashed on bad LaTeX, and grew into a general assistant for
study and work: it computes instead of guessing, analyzes your data, creates and translates Office documents,
reads big PDFs in parts and compares papers, looks at your screen, works on the files of a folder, connects to other
programs through MCP, searches your notes and the web, generates images and talks. A short guided setup on the first
start picks a model that fits your GPU.

The interface is available in **English and Italian** (Settings → Interface language).
How much each tool does (results per search, pages read, plan steps, agent rounds, answer length, time limits) is set in **Settings → Tools**: every box shows its default value and ↺ brings it back.

![Studiolo studying four open-access papers on LLM quantization and answering a follow-up question](docs/demo.gif)

*Real run, sped up (the study takes about 8 minutes on a laptop RTX 5070 Ti, 12 GB): gemma4:26b reads four CC-BY papers
([2310.10944](https://arxiv.org/abs/2310.10944), [2407.03211](https://arxiv.org/abs/2407.03211),
[2505.08620](https://arxiv.org/abs/2505.08620), [2506.05664](https://arxiv.org/abs/2506.05664)), fills a card for each,
compares them and answers with page citations. The answers are unedited.*

## What it can do

| Ask for… | What happens |
|---|---|
| a calculation, a formula, a unit conversion | the model writes and runs Python (numpy, scipy, sympy) and answers with the computed numbers |
| an analysis of a CSV or Excel file | first the raw rows, then the processed data (tables, charts), then its own reading, outliers included |
| a Word report, an Excel sheet, a PowerPoint deck | real `.docx` / `.xlsx` / `.pptx` files with headings, tables and formulas, with **Open** and **Save** buttons |
| the translation of a document | Word, PowerPoint, Excel, Markdown or PDF translated whole, keeping headings, tables and styles (a PDF becomes a Word file) |
| "what is on my screen?" | 🖥 lets you pick a window or an area; the model sees it and explains errors, charts or dialogs |
| tidying a folder of papers | titles, years and DOIs read from the PDFs, clear names (*Author Year - Title.pdf*), duplicates set aside, a BibTeX file; every move needs your OK and can be undone |
| an app or a simulation | it opens in a side panel; if it throws an error the model gets the error and fixes it (twice in a row by default) |
| your calendar, a database, GitHub… | through any [MCP](https://modelcontextprotocol.io) server you add in Settings; actions ask for confirmation |
| questions on your notes, PDFs, papers | answers with file names and page numbers (see below) |

## Getting reliable answers from documents

A local model reports the **numbers and facts of a single document** well: they come from the cards and the pages it
rereads. Mistakes cluster in **generalizations across documents** ("both", "all", "none"). So:

- ask for evidence: *"quote the exact sentence and the page"*;
- ask document by document and compare yourself, rather than *"what do they have in common?"*;
- one question at a time; turn on 💡 Think for comparisons;
- after an answer, **✓ Check the answer** (above the input box) makes the model recheck its cross-document claims.

When you attach documents, example questions written this way appear above the input box. The Guide (📖) has more.

## Features

**Chat and rendering**
- Full Markdown, LaTeX (KaTeX), syntax-highlighted code, SVG and Mermaid diagrams. A broken formula shows in red
  instead of crashing the app.
- Code blocks can be edited in place (with original / modified / side-by-side views) and run: Python, bash,
  JavaScript, C and C++, with live output, keyboard input, matplotlib plots and windowed programs (SDL2, SFML, raylib…).
- HTML apps and simulations open in an isolated side panel.

**Tools the model uses on its own**
| Tool | What it does |
|---|---|
| `run_python` | calculations, data and Office files (numpy, scipy, sympy, pandas, matplotlib, python-docx, openpyxl, python-pptx; installable from Settings) in a bubblewrap sandbox (no network, home read-only); the files it writes come back with Open and Save |
| `translate_document` | translates a whole attached document keeping its format |
| `search_notes` | hybrid search (BM25 + embeddinggemma) over your folders: PDF, docx, odt, pptx, Markdown, LaTeX, code, notebooks |
| `web_search`, `fetch_url` | web search via Tavily, a local SearXNG or DuckDuckGo, only when the Internet switch is on |
| `generate_image` | local image generation with stable-diffusion.cpp and Z-Image Turbo (Vulkan) |
| `ask_user` | asks you a multiple-choice question in a small popover (quizzes, guided choices) |
| `save_memory` | remembers facts about you across chats |
| MCP tools | the tools of the MCP servers you configure (stdio or HTTP); each call asks first, unless the server marks it read-only |

**Agent mode.** The model works inside one folder you pick: it lists, reads and searches files freely, and asks
your approval for every edit (shown as a diff), every command and every rename or move. Every change can be undone.
For folders of PDFs it can scan the papers (title, year, DOI, duplicates) and rename them all in one approved step.

**Plans for demanding tasks.** A quick classifier decides whether a request needs a plan. If so, the model writes
2–8 steps and each step runs in a fresh assistant with a clean context and the same tools; the final answer
combines the results. Progress is shown live and every step can be opened.

**Long documents.** For reports, theses or manuals the plan has up to 12 section steps. Then a reviewer reads the
whole document and lists contradictions, repetitions, inconsistent terms and gaps; only the flagged sections are
rewritten, and the document is assembled without asking the model to retype it.

**Big PDFs.** A PDF (or text file) larger than 45% of the context window is not pasted into the prompt. It is
stored page by page and read in parts, each by a fresh assistant that writes a summary with page numbers and the
material relevant to your question. Follow-up questions get the document map plus two tools,
`search_document` and `read_document_pages`. Tested on a 314-page manual (about 216k tokens) with a 40k context:
13 parts, answer in under 8 minutes, correct page references.

**Several papers at once.** Attach two or more papers and each gets the same structured card (reference, method,
data, results with numbers, limits, keywords, pages). Then the cards are classified into categories, with a
comparison table and the main findings marked as agreeing, conflicting or single-source. Questions whose answer
spans several papers trigger a keyword search across all of them and an exact check of which papers and pages
mention each name, so answers like "which hardware appears in more than one paper" are grounded.

**Everything else**
- Chat compaction at 80% of the context: the first exchange and the recent messages stay verbatim; the middle
  becomes a structured working summary that is updated, never re-summarised.
- PDF study view: the page you are looking at (text and image) goes with your question.
- Deep research: 4–6 searches, up to 10 pages read in parallel, a second pass on gaps, a cited report.
- Voice: hands-free conversation (Whisper large-v3-turbo + Piper, spoken sentence by sentence while the model
  writes), dictation, read aloud.
- Model manager: search Ollama and Hugging Face GGUF models, with a fit-in-VRAM indicator for each size. Split (multi-file) GGUFs, which Ollama refuses, are downloaded with resume and imported automatically.
- Chats with full-text search, categories and a trash; PDF export.

## Inside VS Code

The extension in `vscode/` puts Studiolo inside VS Code as a coding assistant: a movable editor tab (Ctrl+Alt+J),
🕘 with the chats of the open folder, the model sees the open file and selection (⧉ under the box), new chats rooted in the open folder
(🤖 Agent works on the project files). It is the same program without its window (`shell_vscode.py`), sharing chats and
settings with the app. Install it from the app: **Settings → ＋ Add to VS Code** (VS Code or VSCodium, Flatpak too; from source also `python3 vscode/build_vsix.py --install`).

## Engines

By default Studiolo runs its own **Ollama** (downloaded by the installer, on port 11435). If you already use another
local server, pick it in **Settings → Model → Engine**:

| Engine | Default address |
|---|---|
| Built-in Ollama | managed by the app |
| LM Studio | `http://127.0.0.1:1234/v1` |
| llama.cpp server (`llama-server`) | `http://127.0.0.1:8080/v1` |
| Jan | `http://127.0.0.1:1337/v1` |
| vLLM | `http://127.0.0.1:8000/v1` |
| Any other OpenAI-compatible server | your URL, plus an API key if it needs one |

With an external server, start it and load a model there first, and set **Context** in Settings to the server's
context size (the app uses it to decide how much text it can send). Streaming, tool calls (Python, documents, web,
images…), JSON-schema answers, images and embeddings all go through the OpenAI-compatible API; model downloads and
GPU memory are handled by that server. Code: `backend.py`.

## Requirements

| | Linux | Windows | macOS |
|---|---|---|---|
| Status | main platform, used every day | starts and works on real Windows machines (GitHub Actions) | starts on real Macs, Intel and Apple silicon (GitHub Actions); **not yet tried by hand** |
| System | x86_64, GTK4 + libadwaita + WebKitGTK 6.0 (Fedora, recent Ubuntu/Debian) | Windows 10/11 64-bit (WebView2 is built in) | macOS 13 or newer, Apple silicon recommended |
| Engine | installed by `installa.sh` | [Ollama for Windows](https://ollama.com/download) or LM Studio | [Ollama for macOS](https://ollama.com/download) or LM Studio |
| Python | system Python 3 + PyGObject (no pip packages) | Python 3.11+ from python.org | Python 3.11+ (python.org or Homebrew) |

Hardware: an NVIDIA GPU is recommended on Linux and Windows. gemma4:26b wants about 12 GB of VRAM; with 8 GB use
gemma4:e4b, and without a GPU gemma4:e2b (slow). On a Mac with Apple silicon the model uses the shared memory:
16 GB for gemma4:e4b, 32 GB or more for gemma4:26b. Optional: about 1 GB for voice, about 7 GB for image generation.

## Install

```bash
git clone https://github.com/has2903/studiolo.git
cd studiolo
./installa.sh
```

The installer is re-runnable and asks before each long download. It installs the system packages, the Ollama
engine in `~/.local/share/studiolo/`, optionally the voice environment, a chat model chosen for your GPU,
optionally the image models and the stable-diffusion.cpp binaries, and a launcher in the applications menu.

Then open **Studiolo** from the menu, or run `python3 studiolo.py`.

### Windows and macOS

The same app runs in a [pywebview](https://pywebview.flowhq.io/) window (WebView2 on Windows, WebKit on macOS).
macOS support is new: the app starts on real Macs (Intel and Apple silicon) in the automatic checks, but nobody
has used it by hand on a Mac yet. Reports are welcome. Image generation on a Mac needs Apple silicon.

**Ready-made builds** are on the [Releases](https://github.com/has2903/studiolo/releases) page (`Studiolo-windows.zip`,
`Studiolo-macos-apple-silicon.dmg`, `Studiolo-macos-intel.dmg`); they still need Ollama (step 1). They are not signed: on Windows click **More info →
Run anyway**; on macOS right-click the app and choose **Open** the first time. Voice is not included in these builds:
for voice, run from source as below.

1. Install [Ollama](https://ollama.com/download), start it and download a model, for example
   `ollama pull gemma4:e4b` (or `gemma4:26b` with 16 GB of VRAM). LM Studio or another OpenAI-compatible server
   also works: pick it in **Settings → Model → Engine**.
2. Install Python 3.11 or newer. On Windows use the installer from [python.org](https://www.python.org/downloads/)
   and tick **"Add python.exe to PATH"**; on macOS use python.org or `brew install python`.
3. Download Studiolo (**Code → Download ZIP** on GitHub, then unzip it) or clone it, and install its few libraries:

   ```bash
   git clone https://github.com/has2903/studiolo.git
   cd studiolo
   python -m pip install -r requirements.txt
   ```

   (on macOS write `python3` instead of `python`).
4. Start it with `python studiolo.py` (macOS: `python3 studiolo.py`).

Optional extras: voice with `python -m pip install -r requirements-voice.txt`, then download a voice in
**Settings**; image generation by clicking the grey 🎨 switch (it downloads stable-diffusion.cpp for your system
and the models, about 6.7 GB).

Differences from Linux: generated code runs **without the bwrap sandbox** (there is none on these systems), so
read what the model runs; PDF export opens the system print dialog (choose "Save as PDF"); PDFs are read with
pypdfium2 instead of poppler; Ollama is the official app on port 11434, sharing its models.

Packaged builds (`Studiolo.exe`, `Studiolo.app`) are made by GitHub Actions (`.github/workflows/build.yml`,
`packaging/build.py`), which also starts the app on real Windows and macOS machines as a check.

The local SearXNG search engine is optional; the templates are in `extra/searxng/` (see the Italian README,
"SearXNG su un altro PC").

## How it works

```
┌──────────── GTK4 / libadwaita window (studiolo.py) ──────────────┐
│  WebKitGTK: the whole UI is a local web page (web/)                 │
│     app.js ──postMessage──► Python ──evaluate_javascript──► app.js  │
└───────┬──────────────┬──────────────┬──────────────┬────────────────┘
        │ HTTP         │ processes    │ processes    │ files
        ▼              ▼              ▼              ▼
   Ollama (CUDA)   bwrap+python   sd-cli (Vulkan)  data/ (chats, memories,
   port 11435      run_python     images           notes index, documents)
                   ▶ Run          Whisper, Piper
```

- The UI is HTML/CSS/JS in `web/`; all libraries (marked, KaTeX, highlight.js, Mermaid, DOMPurify) are vendored, so
  it works offline.
- The page sends `{op: ...}` JSON messages; Python dispatches them to `do_<op>` methods and answers through
  `window.fromBackend({kind: ...})`. Long jobs run in threads, so the window never blocks.
- The app starts its own Ollama on port 11435 and stops it, with all child processes, when it closes.

| File | Role |
|---|---|
| `studiolo.py` | window, bridge, chat loop, tools, plans, document pipelines |
| `docs.py` | document store, page splitting, keyword search, shared names across papers |
| `agent_tools.py` | agent mode file and command tools, confined to the chosen folder |
| `papers.py` | reading titles, years, DOIs and duplicates from PDFs; planned, undoable renames |
| `datafile.py` | data and Office attachments: kept on disk, previewed for the model |
| `translate.py` | document translation that keeps the format |
| `screen.py` | screen capture (system portal on Linux, screencapture on macOS, PowerShell on Windows) |
| `mcp_client.py` | MCP client (stdio and streamable HTTP) |
| `pylibs.py` | checks and installs the Python libraries for calculations, data and documents |
| `notes.py` | notes index and hybrid search |
| `research.py` | deep research |
| `web_tools.py` | web search and page fetching |
| `imagegen.py` | image generation |
| `voice.py`, `voice_worker.py`, `stt.py` | voice |
| `backend.py` | engine: Ollama, or an OpenAI-compatible server (LM Studio, llama.cpp, Jan, vLLM) |
| `models_mgr.py` | model search and downloads |
| `web/` | the interface |
| `web/i18n.js`, `web/i18n/en.js`, `web/guide.en.js` | translations: the source text is Italian, the English dictionary is keyed by it |

## Translations

UI strings are written in Italian in the source. `tr("…")` translates a string and the `` L`…${x}…` `` tag translates
only the fixed parts of a template, never the inserted values, so chat content is never touched. Static HTML is
translated once at startup. Adding a language means adding `web/i18n/<lang>.js` (and a guide file); messages
from the Python side go through `Window.ui()` and the `UI_EN` table. With the English interface, the internal
assistants (document reading, cards, reviewer) are also told to write in English.

## Tests

```bash
bash tests/run_all.sh
```

Logic tests use a fake model and a fake window, so they need no GPU and no Ollama. UI tests drive the real page
in a WebView that is never shown.

## Privacy

Everything personal lives in `data/` (chats, memories, settings and API keys, read documents, files the model
created), which is ignored by git and left out of shared archives. Web search only happens when you turn the
Internet switch on; the screen is captured only when you press 🖥 and choose what to share; MCP servers are programs
you add yourself, and every action they take asks you first.

## License

[MIT](LICENSE). The vendored libraries keep their own licenses (see `web/vendor/LICENSE-*`); models and voices
are downloaded at run time under their own licenses.
