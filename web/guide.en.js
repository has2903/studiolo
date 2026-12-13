/* In-app guide, English version of guide.js (same ids and examples, translated). */
const GUIDE_EN = [
  { id: "start", icon: "👋", title: "First steps", text: `
Type in the box at the bottom and press **Enter** (Shift+Enter adds a new line). The model answers as it writes; **■** stops it. Meanwhile you can open other chats to read them: the answer goes on and is saved by itself.
- Below the box, on the right, pick the **model** (at the bottom of the list *⚙ Manage models…*) and **💡 Think**;
  on the left **＋** opens the menu with 📎 attachments, 🖥 screen, 📄 PDF, 🔬 research and 🎙 conversation; next to it is 🎤 dictation.
- At the top pick the **agent** (the role: Tutor, Programmer…).
- The **switches** in the **＋** menu (under *Tools*) say what the model may use on its own: 🐍 Python, 📚 Notes, 🎨 Images, 🌐 Internet, ❓ Questions, 🤖 Agent.
  How much each one does (results, pages, steps, times, answer length) is set in **Settings → Tools**: every box shows the default value and **↺** brings it back.
- Can't remember what you need? Type the request: **suggestions** appear above the box ("🐍 Turn on Python", "📊 Attach the data file"…). One click turns them on, ✕ hides them for that chat; nothing turns on by itself.
- **Ctrl+N** opens a new chat; chats are in the sidebar and can be searched and grouped.
- Everything runs on your PC: nothing leaves it, except when you turn on 🌐 Internet.`,
    ex: [{ p: "Hi! What can you do? Answer with a short list." }] },

  { id: "math", icon: "∑", title: "Formulas, tables and diagrams", text: `
The model writes formulas in LaTeX and the app renders them (\`$x^2$\` inline, \`$$...$$\` on their own line). Tables,
**Mermaid** diagrams (flows, sequences, mind maps) and **SVG** drawings are shown ready too; the "Code" button
shows the source.`,
    ex: [{ p: "Write the formula of the Fourier transform and explain every symbol." },
      { p: "Make a Mermaid diagram of the life cycle of a process in an operating system." },
      { p: "Comparison table of the Euler, Runge-Kutta 4 and Verlet methods: order, stability, cost." }] },

  { id: "code", icon: "✎", title: "Code: edit and compare", text: `
Every code block has **✎ Edit**: type inside the block (it stays highlighted). Tab = 4 spaces, Ctrl+Enter closes
and runs, Esc closes. On the first edit the original is kept: **Edited / Original / Side by side** (changed lines
are highlighted) and **↺ Restore**. It works for every language: Python, C/C++, MATLAB, LaTeX, Markdown…
Markdown and LaTeX also have **Preview**, which updates as you type.`,
    ex: [{ p: "Write a C++ program that simulates a falling body with drag, with g and mass as constants at the top." },
      { p: "Write a short LaTeX document with a title, one section and the Schrödinger equation." }] },

  { id: "run", icon: "▶", title: "Running code", text: `
**▶ Run** on Python, bash, JavaScript, **C and C++** blocks: the output arrives live and ■ stops it.
- matplotlib plots (\`plt.show()\`) and saved images appear below.
- If the program reads from the keyboard (\`cin\`, \`input()\`), there's an ⌨ box below the output.
- C/C++ with a window (SFML, SDL2, raylib, OpenGL): the libraries are linked automatically.
- If it fails, **🔧 Fix** sends it back to the model with the error message.`,
    ex: [{ p: "C++ program that asks the user for two numbers and prints their greatest common divisor." },
      { p: "Python code that plots sin(x) and cos(x) between 0 and 2π with matplotlib." }] },

  { id: "python", icon: "🐍", title: "The model's Python (calculations)", text: `
With **🐍 Python** on, the model runs code on its own to do the maths instead of guessing: linear algebra,
numerical integrals, statistics, plots. It runs sandboxed, with no network and no way to change your files. Every
run is in a box you can open.`,
    ex: [{ p: "Compute the eigenvalues and eigenvectors of the matrix [[2,1],[1,3]] and check the result.", on: ["tools-toggle"] },
      { p: "Numerically integrate e^(-x^2) between 0 and 3 and compare with the exact value.", on: ["tools-toggle"] }] },

  { id: "data", icon: "📊", title: "Analyzing data", text: `
Attach a **CSV, Excel, ODS or JSON** file (📎 or drag it): the file stays on your PC and the model opens it with Python.
The answer has three parts: **Raw data** (the first rows as they were), **Processed data** (computed tables and
charts) and **What I make of it** (its reading, anomalies included). It does not clean the data unless you ask. The
data libraries are needed: if they are missing it offers to install them, or install them from Settings.`,
    ex: [{ p: "Analyze this file: trend, odd values and a chart.", on: ["tools-toggle"] }] },

  { id: "office", icon: "📝", title: "Word, Excel and PowerPoint documents", text: `
Ask for a document and the model creates it with Python: **Word** with real headings and tables, **Excel** with formulas
(=SUM…) and a frozen first row, **PowerPoint** in 16:9 with a theme and a few lines per slide. With 🎨 Images on, the generated images go into the
slides. Below the step you get **Open** (with the default program) and **Save…**; with 📋 Plan the files made in the steps
are collected at the end of the answer. You can also attach a Word or PowerPoint file: the model reads its text and can save an
edited version.`,
    ex: [{ p: "Make me an Excel sheet for a monthly budget with income, expenses by category, totals and savings.", on: ["tools-toggle"] },
      { p: "Make a 5-slide PowerPoint presentation about solar panels.", on: ["tools-toggle"] }] },

  { id: "translate", icon: "🌐", title: "Translating documents", text: `
Attach a **Word, PowerPoint, Excel, PDF or Markdown** file and ask for a translation: the model translates the whole
document piece by piece, keeping headings, tables, bold text and slides, and gives you the translated file with
**Open** and **Save…**. A PDF becomes a Word document (a PDF's layout cannot be rewritten). 🐍 Python must be on.`,
    ex: [{ p: "Translate the attached document into Italian.", on: ["tools-toggle"] }] },

  { id: "screen", icon: "🖥", title: "Reading the screen", text: `
**＋ → 🖥** below the box: choose what to show (a window, an area or the whole screen; on Linux the system asks) and the
capture becomes an attached image. Write your question or just send: the model describes what it sees and what matters
(an error, a chart, what to click). Nothing is captured until you press 🖥.`, ex: [] },

  { id: "tidypapers", icon: "🗂", title: "Tidying a folder of papers", text: `
With **🤖 Agent** on a folder of PDFs, ask to tidy them: the model reads titles, years, DOIs and duplicates, and proposes
the names (*Author Year - Title.pdf*) and the duplicates for **Doppioni/** in one list to approve. Nothing is deleted
or overwritten, and **↺ Undo** puts everything back. It can also write the bibliography to a .bib file.`,
    ex: [{ p: "Tidy the papers in this folder: clear names, duplicates aside and a BibTeX bibliography.", on: ["agent-toggle"] }] },

  { id: "mcp", icon: "🔌", title: "External tools (MCP)", text: `
MCP is a standard way to give an assistant new tools: a calendar, a database, GitHub, a program of yours. In
**Settings → Tools → Advanced → External tools** paste the configuration in the same format other assistants use
(\`{"mcpServers": {"name": {"command": "…", "args": […]}}}\`, or \`"url"\` for an HTTP server) and press **Test** to
see the tools. The model uses them when needed; every action asks **Allow / Decline**, except those the server marks as
read-only. \`"disabled": true\` turns a server off, \`"trust": true\` skips the confirmation.`, ex: [] },

  { id: "notes", icon: "📚", title: "Notes", text: `
With **📚 Notes** the model searches your documents (PDF, Word, PowerPoint, Markdown, code) in the folders chosen in
**Settings**, and cites file and **page**. The search is twofold: by **words** and by **meaning** (embeddinggemma),
so it finds a passage even when it uses different words from the question ("damping" ↔ "viscous friction").
The *Study from notes* agent always searches there before answering.`,
    ex: [{ p: "What do my notes say about the Laplace transform?", on: ["notes-toggle"] },
      { p: "Where in my notes do they talk about how a system loses energy over time?", on: ["notes-toggle"] }] },

  { id: "pdfstudy", icon: "📄", title: "Studying a PDF", text: `
**＋ → 📄** next to the box opens a PDF **to the left of the chat**. Scroll the pages: the question you write is about the
page you're looking at (text + image of the page, so the model also sees formulas and figures). In the bar above
the box choose whether to attach the page; the 📄 chip on your message takes you back to that page.`,
    ex: [{ p: "Explain this page step by step, like in a lecture." },
      { p: "Give me 3 exam questions on this page, without solutions." }] },

  { id: "research", icon: "🔬", title: "Deep research", text: `
Press **＋ → 🔬** and write the question: the model plans 4-6 searches, reads up to 10 pages, takes notes, looks for
what's missing and writes a **report with numbered sources** [1], [2]… In 2-4 minutes. You see the steps as it works.`,
    ex: [{ p: "State of the art in 2026 of numerical solvers for stiff differential equations: methods, libraries, comparison." }] },

  { id: "panel", icon: "⧉", title: "Apps and simulations in the panel", text: `
Ask for an app, a game, a simulation or an interactive chart: the model writes an HTML file and the app opens it
**in a panel next to the chat**, ready to use. **Code** shows the source; if you edit it with ✎ the panel
updates; **Save** saves it as .html (it opens in any browser). Every HTML or SVG block has **⧉ Panel**.`,
    ex: [{ p: "Make an interactive simulation of a damped pendulum with sliders for length, damping and initial angle." },
      { p: "Create a clickable 5-question quiz on derivatives, with a final score." }] },

  { id: "images", icon: "🎨", title: "Images", text: `
With **🎨 Images** the model generates images on the GPU (about 20 seconds). You can ask for landscape or
portrait; below the image there are Save and Open. Images attached with 📎 are instead **looked at** and described.`,
    ex: [{ p: "Generate an image of a futuristic robotics lab, illustration style, landscape format.", on: ["images-toggle"] }] },

  { id: "web", icon: "🌐", title: "Internet", text: `
With **🌐 Internet** the model searches the web (Tavily, then a local SearXNG, then DuckDuckGo) and reads pages, citing the sources.
When it's off, nothing leaves the PC.`,
    ex: [{ p: "What is the latest Fedora release and what's new in it?", on: ["web-toggle"] }] },

  { id: "ask", icon: "❓", title: "Questions with options", text: `
With **❓ Questions** the model can ask you questions with clickable options above the box (keys 1–5 to choose, or type
your own answer). It does so when the answer changes the result, or when you ask it to quiz you.`,
    ex: [{ p: "Quiz me with 3 multiple-choice questions on derivatives, one at a time.", on: ["ask-toggle"] }] },

  { id: "agents", icon: "🎭", title: "Agents (roles)", text: `
The menu next to the model picks the **agent**: a role with its own instructions (Tutor, Programmer, Translator…) that
can also turn on the right tools by itself. **⚙ Manage agents…** (last item) creates your own agents or edits
the existing ones. Every chat remembers its agent.`,
    ex: [{ p: "Explain Gauss's law for the electric field.", agent: "tutor" }] },

  { id: "agentmode", icon: "🤖", title: "Agent mode on files", text: `
With **🤖 Agent** the model works on a **folder** you choose (📂 above the box): it explores the project, edits the
files, builds and tests until it works. Reading is free; **before editing a file or running a command it asks for your
approval**, showing the change in green/red. "Always allow in this chat" stops it asking every time,
**↺ Undo** puts a file back as it was. It can't touch anything outside the folder.
In commands, \`python\`, \`python3\` and \`pip\` are those of the **Python interpreter** chosen in Settings → Tools (e.g. a micromamba environment).`,
    ex: [{ p: "Look at the project in this folder and tell me in 5 lines what it does and how to start it.", on: ["agent-toggle"] },
      { p: "Create a file test.cpp that prints the primes up to 100, compile it and run it.", on: ["agent-toggle"] }] },

  { id: "memory", icon: "🧠", title: "Memory", text: `
The model remembers stable facts about you across all chats (what you study, preferences, projects). You can say "remember
that…", or manage them in **Settings → Memory**.`,
    ex: [{ p: "Remember that I study engineering and prefer explanations with numerical examples." }] },

  { id: "msg", icon: "⇄", title: "Below every message", text: `
- **Copy**, **Regenerate** (a new answer), **⇄ Compare** (the same question to another model, side by side).
- **🔊 Read aloud** reads the answer out loud (Piper, a natural voice, or espeak): voice and speed in Settings → Voice → *Reading voice*.
- On your own messages: **Edit** and resend.`, ex: [] },

  { id: "voice", icon: "🎤", title: "Dictation", text: `
🎤 next to the box (or **Ctrl+M**): speak, click again, and the text is typed, in Italian or English
(Whisper large-v3-turbo, on the PC, about 2 s). Esc cancels.`, ex: [] },

  { id: "conv", icon: "🎙", title: "Voice conversation", text: `
**＋ → 🎙** (or **Ctrl+Shift+M**) and talk without touching anything: the app notices when you've finished, the model answers
**aloud** (Piper, a natural voice) as it writes, then listens again. You can **interrupt it by speaking**. In this
mode the model answers briefly, in spoken style; the chat is still written as usual. **■ End** in the blue bar.
Tip: with loud speakers use headphones, so its voice isn't mistaken for yours.
The voice is chosen in Settings → Voice → *Reading voice* (Italian and English voices; they are downloaded there).`,
    ex: [{ p: "Let's review thermodynamics out loud: ask me one question at a time and correct me." }] },

  { id: "models", icon: "⬇", title: "Models and engine", text: `
In the model menu, **⚙ Manage models…**: see the installed models (size, which one is in GPU memory),
delete them, free the GPU memory, and give them a name of your own with **Rename** (the one you see in the chat bar;
the real name stays linked, and leaving it empty goes back to it). **Find and download** searches all open models, the Ollama library
and **Hugging Face** (GGUF): open a result to see its versions with size and memory needed. 🟢 fits entirely in the
GPU, 🟡 partly on the CPU (slower), 🔴 too large. The **recommended** version is the best one that
fits your GPU; **Download** with one click, with a progress bar. Hugging Face models split into several files
(which Ollama alone cannot download) are fetched piece by piece and imported automatically. **Make independent of Alpaca** copies the engine and moves the models into the app's folder:
then Alpaca can be uninstalled. **Check for updates** downloads the latest Ollama from GitHub.

**Other engines:** if you already use **LM Studio**, **llama.cpp server**, **Jan** or **vLLM**, pick it in
**Settings → Model → Engine** (the address fills itself in). Start it and load a model first; models are managed there, and
«Context» should match the server's. Everything else (tools, documents, images) works the same.`, ex: [] },

  { id: "files", icon: "📎", title: "Attachments", text: `
**＋ → 📎**, drag or paste: **images** (the model looks at them), **PDFs** (text, or pages as images if scanned),
**data** (CSV, Excel, ODS, JSON: they stay on your PC and the model opens them with Python), **Word and PowerPoint**
(text for the model, editable file), text and code files. 🖥 attaches a screen capture.`, ex: [] },

  { id: "chats", icon: "🗂", title: "Chats, categories and export", text: `
In the sidebar: search chats, **＋ New category**, drag a chat onto a category or use 📁. 🗑 moves
a chat to the trash (and asks whether to remove the attachments only it used). **⤓ Export** at the top saves the chat
as Markdown or PDF, with formulas and images.

**⚙ Settings → App and data → 🗂 Data…** explains the data folder: how much space each part takes, which chat uses each attachment,
and the ones no chat uses any more, to move to the trash with one click. At startup Studiolo checks GitHub for a new version: **Update** downloads it and reopens the app updated, ✕ closes the
notice (turn the check off in **⚙ Settings → App and data → Updates**). **⚙ Settings → App and data → Uninstall…** removes Studiolo from
the PC: you choose whether to delete chats, downloaded models and the engine too. Names in the folder are readable: chats are
"2026-12-12 Title [code].json", attachments "2026-12-12 report.pdf/".`, ex: [] },

  { id: "keys", icon: "⌨", title: "Shortcuts and zoom", text: `
| Keys | Effect |
|---|---|
| Enter / Shift+Enter | send / new line |
| Ctrl+N | new chat |
| Ctrl+M | dictation |
| Ctrl+Shift+M | voice conversation |
| Esc | stop the answer |
| Ctrl + wheel, Ctrl + +/− | zoom the chat only |
| Ctrl+0 | zoom to 100% |`, ex: [] },

  { id: "bigdoc", icon: "📄", title: "Big PDFs and several papers together", text: `
Go ahead and attach a PDF or text file larger than the model's memory (a book, a manual, a thesis): the app notices
right away (the chip shows «N p. · in parts») and, when you send the question, the model **reads it in parts**: a fresh assistant
for each group of pages takes notes on what it contains and on what your question needs, then the model answers
**citing the pages**. In the 📄 box you see the parts progress.

The notes stay as a **map of the document**: for later questions the model doesn't reread everything, it searches the document
and rereads only the pages it needs. A 314-page manual is read in about 8 minutes; after that answers are as fast as usual.

**Several papers together (📚):** attach several PDFs to the same message. If together they don't fit in memory, each document is
read by a separate assistant that fills in the same **card** for all (method, data, results with numbers, limits, with
pages); then the model **classifies** them into categories, builds a **comparison table** and marks where they agree or
conflict. You can also ask for a **report**: it's written section by section with citations and checked at the end.`,
    ex: [] },

  { id: "docask", icon: "🎯", title: "Questions about documents: reliable answers", text: `
The model almost always gets the **numbers and facts of a single document** right: they come from the cards and from the
pages it rereads. Mistakes are mostly in **generalizations across several documents** ("both", "all", "none", "unlike
the others"): there it can link things the texts don't say. A few habits avoid nearly all of them.

- **Ask for evidence:** "quote the exact sentence and the page". A sentence without a page is worth less.
- **Document by document:** ask how *each one* does it and do the comparison yourself, instead of "what do they have in common?".
- **One question at a time:** five requests at once produce a long text where mistakes hide.
- **💡 Think** on for comparisons: slower, but it connects things better.
- **Check the pages:** open them in the 📄 pane next to the chat, it takes a few seconds.
- **Ask for a check:** after the answer, the **✓ Check the answer** button (above the input box) makes it recheck
  the sentences about more than one document.

When you attach documents, example questions written this way appear above the input box: click one and adapt it.`,
    ex: [{ p: "For each document: method, data and main result with the numbers and the page. Then a comparison table." },
      { p: "Where do they agree and where do they differ? For each point, quote the exact sentence from each document with the page; if a document doesn't discuss it, say so." },
      { p: "Check your last answer: for every sentence about more than one document (both, all, none, unlike), quote the exact passage from each with the page. Correct or remove whatever you can't find." }] },

  { id: "plan", icon: "📋", title: "Demanding tasks (plan)", text: `
With **📋 Plan** on (in the ＋ menu), when you ask for work with several parts (a study, a report, a code
project, a multi-stage analysis) the model first **writes a plan** of 2-8 steps, then **does each step with a fresh
assistant** that has a clean context, the same tools and detailed instructions (plus the results of earlier steps), and at the
end writes you **the complete answer**. All automatic: in the box you see the steps progress (○ to do, ✱ running,
✓ done) and by opening a step you read what it did. ■ stops everything. Simple questions get the usual direct answer.

**Long texts (reports, papers, theses):** each step writes a section; then a **reviewer** reads it all and looks for
contradictions, repetitions, terms or symbols that differ between sections, gaps and missing requirements; the sections with problems
are fixed and the document is assembled and shown in full.`,
    ex: [{ p: "Give me a complete study of the damped simple pendulum: (1) equation of motion and solution for small oscillations, (2) period and half-life with Python for L=1.2 m and b=0.15 1/s, (3) linear vs nonlinear comparison at 60 degrees, (4) conclusions.", on: ["plan-toggle", "tools-toggle"] }] },

  { id: "compact", icon: "📝", title: "Chat memory and compaction", text: `
The small bar at the top right shows how much **chat memory** (context) is used. When it passes **80%**, as soon as
the current answer ends (even a long agent job: never halfway), the model **compacts**: the old messages
in the middle become a working summary (goal, data, decisions, code, formulas, state, your preferences), while
your **initial request** and the **latest messages** stay whole. **In the chat you still see everything**: a line "📝 Conversation compacted here" marks the point, and clicking it
shows the summary or undoes it. Click the bar = **compact now**. If you write while it compacts, the message is sent automatically
as soon as it's done (10-30 seconds).

**Answers cut off for being too long:** an answer (reasoning included, and each step of Plan or Agent) stops at 12,288 tokens.
In Settings → Tools → 💬 Answers raise the **longest answer**, e.g. to 30,000, and keep the **Context** larger than
answer + question (e.g. 65,536). On gemma4:26b every 10,000 tokens of context cost about 0.2 GB.`, ex: [] },

  { id: "share", icon: "⤴", title: "Sharing the app", text: `
Settings → App and data → Share the app: **⧉ Copy link** copies the address of Studiolo on GitHub, **🔗 Open** opens it in the browser.
There the recipient finds ready builds for Windows and macOS, \`installa.sh\` for Linux and the instructions. Your chats,
memories, settings and keys stay on your PC.`, ex: [] },

  { id: "vscode", icon: "⌨", title: "Studiolo inside VS Code", text: `
Studiolo can also live inside **VS Code**, like a coding assistant: same chats, same settings.
Install it with one click: **⚙ Settings → App and data → Studiolo in VS Code → ＋ Add to VS Code** (finds VS Code or VSCodium by itself, Flatpak too); **Remove from VS Code** takes it away.
- **Ctrl+Alt+J** (or the button above the file, or "Studiolo" in the status bar) opens Studiolo in an **editor tab** next to the file: drag it left, right or into another window, like Claude Code. *Studiolo: Open in a new tab* opens another one.
- No list of every chat: **🕘** at the top shows the chats of the open folder (tick the box for the others), **＋** starts a new one. After restarting VS Code the tabs come back on their chat.
- **The model sees the open file**, like Claude Code: under the message box **⧉ file:lines** shows what it sees (the selection, or the lines on screen). Click it to leave it out of the question. Right-click the code → *Chiedi a Studiolo della selezione* copies it into the box.
- The **dot** next to the model: green = in memory, hollow = loads at the first question, red = engine off. **Click it** to start or stop the engine and to load or remove the model: loaded by hand it stays in memory until you remove it. Guide, export and settings are in **⋯** at the top right.
- In a narrow tab the switches live in **🧰** at the top; screen, PDF, research and voice conversation in **＋** under the box.
- New chats start on the **folder open in VS Code**: turn on 🤖 Agent and the model works on the project files (with your confirmation).
- Text files you open from Studiolo open in the editor. Only PDF export has to be done from the app.`, ex: [] },

  { id: "settings", icon: "⚙", title: "Settings", text: `
Interface language, system prompt, temperature, context length, notes folders, reading voice, dictation
language, web search key, code timeout, engine address.`, ex: [] },
];
