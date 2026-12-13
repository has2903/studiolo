"use strict";
translateDom(document.body);
const GUIDE_L = LANG === "en" && typeof GUIDE_EN !== "undefined" ? GUIDE_EN : GUIDE;
/* Studiolo: interfaccia. Il backend Python risponde tramite window.fromBackend(). */

const $ = (s, el = document) => el.querySelector(s);
/* ponte verso il programma: WebKitGTK (Linux) ha window.webkit.messageHandlers.bridge; con pywebview (Windows,
   macOS) c'è window.pywebview.api.post, pronto solo dopo l'evento "pywebviewready": fino ad allora si mette in coda */
const bridgeQueue = [];
function postBridge(s) {
  if (window.studioloBridge) return window.studioloBridge(s);   // dentro VS Code (estensione in vscode/)
  const gtk = window.webkit?.messageHandlers?.bridge;
  if (gtk) return gtk.postMessage(s);
  if (window.pywebview?.api?.post) return window.pywebview.api.post(s);
  bridgeQueue.push(s);
}
window.addEventListener("pywebviewready", () => { while (bridgeQueue.length) window.pywebview.api.post(bridgeQueue.shift()); });
const send = (op, data = {}) => postBridge(JSON.stringify({ op, ...data }));
// con pywebview i link verso l'esterno (web, file degli appunti) vanno all'app predefinita, non dentro la finestra
// (con GTK lo fa già il programma, che intercetta ogni navigazione)
document.addEventListener("click", (e) => {
  if (window.webkit?.messageHandlers?.bridge) return;
  const a = e.target.closest?.("a[href]");
  if (!a || a.getAttribute("href").startsWith("#")) return;
  const url = new URL(a.getAttribute("href"), location.href);
  if (url.protocol === "javascript:" || (url.protocol === location.protocol && url.pathname.startsWith(location.pathname.replace(/[^/]*$/, "")))) return;
  e.preventDefault();
  send("open_link", { uri: url.href });
}, true);
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* testo con i siti dei motori cliccabili (ollama.com/download, lmstudio.ai…): si aprono nel browser */
const linkify = (s) => esc(s).replace(/\b((?:https?:\/\/)?(?:ollama\.com|lmstudio\.ai|jan\.ai|code\.visualstudio\.com|github\.com)(?:\/[\w\-./#?=&;%]*)?)/g,
  (m) => `<a href="${m.startsWith("http") ? m : "https://" + m}" class="ext-link">${m}</a>`);

const DEFAULT_SYSTEM = `Rispondi nella lingua dell'utente. L'interfaccia mostra Markdown.
- Matematica: LaTeX con $...$ in linea e $$...$$ in blocco (supportati anche \\begin{bmatrix}, \\begin{aligned}, \\begin{cases}).
- Codice: blocchi \`\`\` con il linguaggio indicato (python, bash, ...). L'utente può eseguirli con un pulsante; in Python i grafici matplotlib con plt.show() vengono mostrati come immagini.
- Diagrammi: blocchi \`\`\`mermaid. Disegni vettoriali: blocchi \`\`\`svg con un SVG completo.
- App, simulazioni, giochi, grafici interattivi o animati, calcolatrici, quiz cliccabili: scrivi UN file HTML completo e autosufficiente in un blocco \`\`\`html (CSS e JavaScript dentro il file, disegno con <canvas> o SVG, niente librerie esterne né file locali). L'app lo apre in un pannello accanto alla chat dove l'utente lo usa: rendilo bello, con controlli chiari (cursori per i parametri, pulsanti avvia/pausa/reset) e adattabile alla larghezza.
- Correggere un errore nel codice: parti dall'ULTIMA versione che hai scritto e dagli errori riportati (il pannello li manda così come li vede il browser). Trova la causa precisa e cambia solo quello che serve: tieni tutto ciò che già funzionava e le richieste fatte prima. Non riscrivere tutto da capo e non tornare a versioni precedenti. Non dire che il codice è "testato" o "definitivo": non puoi eseguirlo. Se il file è lungo, scrivilo comunque intero (l'utente lo apre così) ma con le stesse parti di prima dove non c'era l'errore.`;

const TOOLS_HINT = `
- File di dati allegati (CSV, Excel…): nel messaggio vedi il percorso, le colonne e le prime righe. Rispondi in tre parti, con questi titoli: **Dati grezzi** (com'è fatto il file e le prime righe, così come sono, in una tabella), **Dati elaborati** (con run_python e pandas leggi il file dal percorso: statistiche, tabelle riassuntive e i grafici utili; cerca sempre i valori anomali (picchi isolati, salti, mancanti, doppioni) e indicali con riga e valore (un singolo punto molto diverso dai vicini è di solito un errore di misura: confrontalo con i punti accanto e dillo); non scartare né correggere dati senza dirlo, e se lo fai spiega cosa hai tolto e perché; descrivi l'andamento con i valori stampati, non con il minimo e il massimo se un valore anomalo li falsa), **Cosa ne ricavo** (la tua lettura: andamenti, anomalie, conclusioni e cosa approfondire).
- Traduzioni: per tradurre un intero documento allegato (Word, PowerPoint, Excel, PDF) usa translate_document con il percorso del file indicato nel messaggio: il formato resta e l'utente riceve il file. Per un testo breve scritto in chat traduci direttamente.
- Documenti Office: se l'utente vuole un documento Word, un foglio Excel o una presentazione PowerPoint, crealo con run_python (python-docx, openpyxl, python-pptx) salvandolo nella cartella corrente con un nome chiaro: l'utente lo vede con i pulsanti Apri e Salva. Curalo come un professionista: titoli e stili veri (non testo in grassetto), tabelle con intestazione e larghezze adatte, in Excel formule vere (=SOMMA…) dove ci sono calcoli e la prima riga bloccata, in PowerPoint formato 16:9 (13,33×7,5 pollici) con un aspetto curato: un tema coerente (sfondo o banda colorata per i titoli, un colore d'accento, titoli 32-40 pt e testo 18-24 pt), un titolo e al massimo 5 punti brevi per diapositiva (senza scrivere •, - o numeri all'inizio: il punto elenco lo mette già PowerPoint; i sottopunti con paragraph.level = 1), e le immagini vere dentro le slide (generate con generate_image e inserite con add_picture dal percorso indicato, o schemi disegnati con matplotlib), mai segnaposto come [inserire immagine]. Non scrivere link al file (niente sandbox: né percorsi): compare da solo sotto la risposta con Apri e Salva. Dentro Word, Excel e PowerPoint niente LaTeX né Markdown ($, **, #): formule in testo semplice (P = V·I, ΔT) o con le equazioni di Word, grassetto con gli stili veri. Per modificare un documento allegato aprilo dal percorso indicato e salva la versione nuova con un nome diverso. Poi riassumi cosa contiene.
- Hai lo strumento run_python (Python con numpy, scipy, sympy, pandas e matplotlib, senza rete). I numeri non li stimi: ogni calcolo non banale (formule con dati, unità di misura, coppie e forze, matrici, equazioni, statistica, conversioni) lo esegui con run_python e nella risposta usi esattamente i valori stampati, con le unità. Se il calcolo è lungo, una sola esecuzione che stampa tutti i risultati. Poi spiega il risultato.`;

const TOOL_MARK = /KXTOOL(\d+)KX/g;

const NOTES_HINT = `
- Hai lo strumento search_notes per cercare negli appunti e documenti dell'utente: usalo quando la domanda riguarda i suoi corsi, appunti o file, e cita i file usati.`;

const IMAGES_HINT = `
- Hai lo strumento generate_image per creare immagini (foto, illustrazioni, disegni) quando l'utente lo chiede: scrivi il prompt in inglese, dettagliato (soggetto, stile, luce, inquadratura). Per grafici di dati usa Python, per diagrammi mermaid o svg. Ogni nuova immagine o modifica richiede una nuova chiamata a generate_image: descriverla a parole non la crea.`;

const WEB_HINT = `
- Hai accesso a internet con web_search (ricerca) e fetch_url (lettura di una pagina). Usali per notizie, fatti recenti, versioni, prezzi e documentazione, o quando non sei sicuro: cerca, poi leggi con fetch_url una o due pagine utili (sempre, prima di dare numeri, versioni o date: gli estratti della ricerca non bastano) e fidati di quello che leggi più che della tua memoria. Cita le fonti con link Markdown [titolo](url). Se una pagina è bloccata (per esempio un controllo anti-robot), prova un altro risultato.`;

const PLAN_HINT = `
- Se la richiesta è un compito impegnativo con più parti (relazione, progetto di codice, analisi in più fasi, studio di
  più argomenti), chiama create_plan con 2-8 passi e brief dettagliati e autosufficienti; poi, con i risultati, scrivi la
  risposta finale completa. Per tutto il resto rispondi direttamente, senza piano.`;
const ASK_HINT = `
- Hai lo strumento ask_user, che mostra all'utente una domanda con opzioni cliccabili e ti restituisce la sua risposta. Usalo in due casi:
  1. la richiesta è ambigua e la risposta cambia davvero il risultato (non per conferme ovvie: in quel caso procedi);
  2. l'utente ti chiede di fargli domande, interrogarlo, fare un quiz o guidarlo in una scelta: allora OGNI domanda va fatta con ask_user, una alla volta (le risposte possibili vanno in options, MAI elencate nel testo), e dopo ogni risposta commenta brevemente e passa alla successiva con un'altra chiamata ad ask_user. La matematica nelle opzioni va in LaTeX con $...$.`;

const AGENT_HINT = (root) => `
- MODALITÀ AGENTE: lavori sui file della cartella ${root}. Strumenti: list_files, read_file, search_files,
  scan_papers (liberi), write_file, edit_file, move_files, run_command (l'utente approva ognuno e può rifiutare: in quel
  caso chiedi cosa preferisce).
  Metodo: 1) esplora (list_files, read_file, search_files) prima di toccare qualcosa; 2) modifiche piccole e mirate con
  edit_file, copiando old_text esatto da read_file; 3) verifica: compila, esegui o lancia i test con run_command e
  correggi finché funziona; 4) alla fine riassumi in poche righe cosa hai cambiato e come provarlo.
  I percorsi sono relativi alla cartella di lavoro. Non inventare il contenuto dei file: leggili.
  Articoli (PDF): scan_papers dà titolo, anno, DOI e doppioni; per rinominare usa «Cognome primo autore Anno - Titolo
  breve.pdf» (autori dall'inizio della prima pagina) con UN solo move_files per tutti; dei doppioni tieni un
  esemplare (rinominato) e sposti solo gli altri in «Doppioni/», mai cancellati; la bibliografia la scrivi con write_file in un file .bib (chiave Cognome+Anno,
  con doi o eprint quando ci sono; quello che non sai lo ometti, non lo inventi).`;

const MODES = {
  generale: { name: tr("Generale"), prompt: "" },
  tutor: { name: tr("Tutor di matematica"), prompt: `
Modalità TUTOR: spiega passo per passo come a uno studente di ingegneria. Mostra i passaggi intermedi in LaTeX, verifica i calcoli numerici con run_python quando possibile, evidenzia gli errori tipici e alla fine fai un breve riassunto e proponi un esercizio simile (senza soluzione, a meno che venga chiesta).` },
  programmatore: { name: tr("Programmatore"), prompt: `
Modalità PROGRAMMATORE: risposte concise e tecniche. Codice completo e funzionante in blocchi con il linguaggio indicato, niente pezzi omessi. Spiega solo l'essenziale, segnala bug, casi limite e complessità. Se puoi, prova il codice con run_python prima di consegnarlo.` },
  studio: { name: tr("Studio dagli appunti"), prompt: `
Modalità STUDIO: prima di rispondere cerca SEMPRE negli appunti dell'utente con search_notes (anche più ricerche con parole diverse). Basa la risposta su quello che trovi, cita i file, e di' chiaramente cosa non è negli appunti.` },
  traduttore: { name: tr("Traduttore"), prompt: `
Modalità TRADUTTORE: traduci il testo dell'utente (italiano↔inglese, o nella lingua che chiede) in modo fedele e naturale, mantenendo formattazione, formule e terminologia tecnica. Nessun commento, solo la traduzione.` },
  sviluppatore: { name: tr("Sviluppatore (agente)"), tools: { "tools-toggle": true, "web-toggle": true, "ask-toggle": true,
    "agent-toggle": true, "notes-toggle": false, "images-toggle": false }, prompt: `
Ruolo SVILUPPATORE: lavori come un programmatore esperto sul progetto nella cartella di lavoro. Prima capisci il progetto
(struttura, file principali, come si compila e si prova), poi fai modifiche piccole, verifichi con run_command (compila,
esegui, test) e correggi finché funziona. Se la richiesta è ambigua chiedi con ask_user. Alla fine: cosa hai cambiato,
in quali file, e il comando per provarlo.` },
  revisore: { name: tr("Revisore testi"), prompt: `
Modalità REVISORE: correggi grammatica, punteggiatura, stile e chiarezza del testo dell'utente mantenendone il senso. Mostra prima il testo corretto, poi un elenco breve delle modifiche principali.` },
};

/* testo del messaggio con i passaggi Python scritti per esteso (per la cronologia e per Copia) */
function expandSteps(m, forExport) {
  return (m.content || "").replace(TOOL_MARK, (_, i) => {
    const st = m.steps?.[+i];
    if (!st) return "";
    if (st.tool === "image") {
      if (!st.image) return `\n[Generazione immagine non riuscita: «${st.code_src}»${st.error ? " (" + st.error + ")" : ""}]\n`;
      return forExport ? `\n\n![${st.code_src.replace(/[\[\]]/g, "")}](${encodeURI("file://" + st.image.path)})\n\n`
        : `\n\n[Immagine generata con generate_image e mostrata all'utente: «${st.code_src}», formato ${st.image.size}, seed ${st.image.seed}]\n\n`;
    }
    if (st.tool === "memory") return `\n[Ricordo salvato: ${st.code_src}]\n`;
    if (st.tool === "mcp") return `\n\n[${st.server}: ${st.code_src}${st.denied ? " (rifiutato)" : st.error ? " (errore: " + st.error + ")" : ""}]\n\n`;
    if (st.tool === "translate") return `\n\n[Traduzione di ${st.code_src} in ${st.lang || "?"}${st.error ? " non riuscita: " + st.error : ""}]\n\n`;
    if (st.tool === "ask") return `\n\n[Domanda all'utente: «${st.code_src}» → ${st.answer || "nessuna risposta"}]\n\n`;
    if (st.tool === "web") return `\n\n[Ricerca su internet: «${st.code_src}» → ${(st.results || []).map((r) => r.url).join(", ") || "nessun risultato"}]\n\n`;
    if (st.tool === "page") return `\n\n[Pagina letta: ${st.code_src}]\n\n`;
    if (st.tool === "research") return `\n\n_Ricerca approfondita: ${(st.research?.sources || []).filter((x) => x.ok).length} fonti utili._\n\n`;
    if (st.tool === "fs") return `\n\n[${FS_LABEL[st.fs]?.[0] || st.fs}: ${st.code_src}${st.denied ? " (rifiutato)" : st.error ? " (errore: " + st.error + ")" : ""}]\n\n`;
    if (st.tool === "notes") return `\n\n[Ricerca negli appunti: «${st.code_src}» → ${(st.results || []).map((r) => r.path.split("/").pop()).join(", ") || "nessun risultato"}]\n\n`;
    let out = st.output || "";
    if (out.length > 1500) out = out.slice(0, 600) + "\n...\n" + out.slice(-800);
    return `\n\n[Python eseguito]\n\`\`\`python\n${st.code_src}\n\`\`\`\nRisultato:\n\`\`\`\n${out}\n\`\`\`\n\n`;
  }).trim();
}

const ICON = {
  send: '<svg class="i" viewBox="0 0 24 24"><path d="M12 19V5M6 11l6-6 6 6"/></svg>',
  stop: '<svg class="i" viewBox="0 0 24 24"><rect x="7" y="7" width="10" height="10" rx="1.5" class="fill"/></svg>',
  mic: '<svg class="i" viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/></svg>',
  dots: '<svg class="i" viewBox="0 0 24 24"><circle cx="6" cy="12" r="1.6" class="fill"/><circle cx="12" cy="12" r="1.6" class="fill"/><circle cx="18" cy="12" r="1.6" class="fill"/></svg>',
};
const SUGGESTIONS = [
  [tr("Spiegami"), tr("la decomposizione SVD con un esempio numerico")],
  [tr("Disegna"), tr("una città futuristica al tramonto, stile illustrazione")],
  [tr("Scrivi in Python"), tr("una simulazione di un pendolo con grafico")],
  [tr("Riassumi"), tr("i miei appunti sulle trasformazioni SE(2)")],
];
function emptyHtml() {
  return L`<div class="empty"><img class="empty-logo" src="../icon.svg" alt=""><h1>Di cosa hai bisogno?</h1>` +
    L`<p>Tutto gira sul tuo PC: formule, codice eseguibile, appunti, immagini.</p><div class="suggest">` +
    SUGGESTIONS.map(([a, b]) => `<button class="sugg" data-text="${esc(a + " " + b)}"><b>${esc(a)}</b><span>${esc(b)}</span></button>`).join("") +
    `</div></div>`;
}

if (window.hljs?.getLanguage("matlab")) hljs.registerAliases(["octave", "m"], { languageName: "matlab" });
const RUNNABLE = new Set(["python", "py", "bash", "sh", "shell", "javascript", "js", "cpp", "c++", "cc", "cxx", "c"]);

const state = {
  settings: {},
  chats: [],
  chat: null,        // {id, title, model, messages: []}
  streaming: null,   // {rid, index}
  attachments: [],   // {name, mime, data(base64), text?}
  models: [],
  memories: [],
};

/* ------------------------------------------------------------------ */
/* Rendering Markdown + LaTeX                                          */
/* ------------------------------------------------------------------ */

const CODE_RE = /(^|\n)(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:\n\2[ \t]*(?=\n|$)|$)|`[^`\n]+`/g;
const MATH_RE = new RegExp([
  String.raw`\$\$([\s\S]+?)\$\$`,
  String.raw`\\\[([\s\S]+?)\\\]`,
  String.raw`\\\(([\s\S]+?)\\\)`,
  String.raw`(\\begin\{(equation|align|gather|multline|alignat|bmatrix|pmatrix|vmatrix|Bmatrix|matrix|cases|array|aligned|split)\*?\}[\s\S]*?\\end\{\5\*?\})`,
  String.raw`(?<![\\$\w])\$(?![\s$])((?:\\\$|[^$\n])+?)(?<!\s)\$(?![\d$])`,
].join("|"), "g");

function renderMath(tex, display) {
  try {
    return katex.renderToString(tex.trim(), {
      displayMode: display, throwOnError: false, strict: "ignore", trust: false,
      output: "htmlAndMathml", maxExpand: 2000,
    });
  } catch (e) {
    return `<span class="katex-error">${esc(tex)}</span>`;
  }
}

function extractMath(src, maths) {
  // la matematica viene tolta PRIMA del markdown (così \\ e _ non vengono rovinati)
  return src.replace(MATH_RE, (m, dd, br, pa, env, _n, inl) => {
    let html;
    if (dd !== undefined) html = `<span class="math-display">${renderMath(dd, true)}</span>`;
    else if (br !== undefined) html = `<span class="math-display">${renderMath(br, true)}</span>`;
    else if (pa !== undefined) html = `<span class="math-inline">${renderMath(pa, false)}</span>`;
    else if (env !== undefined) html = `<span class="math-display">${renderMath(env, true)}</span>`;
    else html = `<span class="math-inline">${renderMath(inl, false)}</span>`;
    maths.push(html);
    return `KXMATH${maths.length - 1}KX`;
  });
}

function protectAndExtract(src, maths) {
  let out = "", last = 0;
  for (const m of src.matchAll(CODE_RE)) {
    out += extractMath(src.slice(last, m.index), maths) + m[0];
    last = m.index + m[0].length;
  }
  return out + extractMath(src.slice(last), maths);
}

marked.use({
  gfm: true,
  breaks: true,
  renderer: {
    code({ text, lang }) {
      lang = (lang || "").trim().split(/\s+/)[0].toLowerCase();
      let kind = "";
      if (lang === "mermaid") kind = "mermaid";
      else if (lang === "svg" || ((lang === "xml" || lang === "html") && /^\s*(<\?xml[^>]*>\s*)?<svg[\s>]/.test(text))) kind = "svg";
      else if (lang === "html") kind = "html";
      const hl = hljs.getLanguage(lang)
        ? hljs.highlight(text, { language: lang, ignoreIllegals: true }).value
        : esc(text);
      const btn = (act, label, cls = "") => `<button data-act="${act}" class="${cls}">${label}</button>`;
      return `<div class="codeblock" data-lang="${esc(lang)}" data-kind="${kind}"><div class="bar">` +
        `<span class="lang">${esc(lang || "testo")}</span>` +
        (kind ? btn("toggle", tr("Codice")) : "") +
        (kind === "html" || DOC_LANGS.has(lang) ? btn("preview", tr("Anteprima")) : "") +
        (kind === "html" || kind === "svg" ? btn("panel", tr("⧉ Pannello")) : "") +
        btn("edit", tr("✎ Modifica")) + btn("copy", tr("Copia")) + btn("save", tr("Salva")) +
        (RUNNABLE.has(lang) ? btn("run", tr("▶ Esegui"), "run") : "") +
        `</div><pre><code class="hljs">${hl}</code></pre></div>`;
    },
  },
});

/* Anteprima dei blocchi Markdown e LaTeX (il LaTeX è approssimato: formule con KaTeX, struttura in HTML) */
const DOC_LANGS = new Set(["markdown", "md", "latex", "tex"]);
function latexToHtml(src) {
  let t = src.replace(/(^|[^\\])%.*$/gm, "$1");                      // commenti
  const body = t.match(/\\begin\{document\}([\s\S]*?)(\\end\{document\}|$)/);
  const title = t.match(/\\title\{([^}]*)\}/)?.[1], author = t.match(/\\author\{([^}]*)\}/)?.[1];
  if (body) t = body[1];
  t = t.replace(/\\maketitle/, (title ? `# ${title}\n\n` : "") + (author ? `*${author}*\n\n` : ""))
    .replace(/\\(sub)*section\*?\{([^}]*)\}/g, (_, sub, x) => "\n" + "#".repeat(2 + (sub ? sub.length / 3 : 0)) + " " + x + "\n")
    .replace(/\\paragraph\{([^}]*)\}/g, "\n**$1** ")
    .replace(/\\textbf\{([^}]*)\}/g, "**$1**").replace(/\\(textit|emph)\{([^}]*)\}/g, "*$2*")
    .replace(/\\texttt\{([^}]*)\}/g, "`$1`").replace(/\\underline\{([^}]*)\}/g, "$1")
    .replace(/\\href\{([^}]*)\}\{([^}]*)\}/g, "[$2]($1)").replace(/\\url\{([^}]*)\}/g, "<$1>")
    .replace(/\\begin\{(itemize|enumerate)\}|\\end\{(itemize|enumerate)\}/g, "\n")
    .replace(/^\s*\\item\s*/gm, "- ")
    .replace(/\\begin\{(center|flushleft|flushright|abstract|quote)\}|\\end\{(center|flushleft|flushright|abstract|quote)\}/g, "\n")
    .replace(/\\(label|ref|cite|vspace|hspace|includegraphics|usepackage|documentclass)\*?(\[[^\]]*\])?\{[^}]*\}/g, "")
    .replace(/\\(noindent|newpage|clearpage|centering|tableofcontents|small|large|Large|bigskip|medskip|smallskip)\b/g, "")
    .replace(/\\\\(?![^$]*\$)/g, "  \n").replace(/~/g, " ");
  return renderMarkdown(t);
}

function renderMarkdown(src) {
  const maths = [];
  const prepared = protectAndExtract(src || "", maths);
  let html = marked.parse(prepared);
  html = DOMPurify.sanitize(html, { ADD_ATTR: ["target"], FORBID_TAGS: ["style", "form", "input"] });
  return html.replace(/KXMATH(\d+)KX/g, (_, i) => maths[+i] ?? "");
}

/* mermaid (2,6 MB) si carica solo la prima volta che serve un diagramma, non a ogni avvio */
let mermaidReady = false, mermaidLoading = null;
function loadMermaid() {
  if (window.mermaid) return Promise.resolve();
  return mermaidLoading ??= new Promise((ok, ko) => {
    const s = document.createElement("script");
    s.src = "vendor/mermaid.min.js";
    s.onload = ok; s.onerror = ko;
    document.head.appendChild(s);
  });
}
function initMermaid() {
  if (mermaidReady || !window.mermaid) return;
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: dark ? "dark" : "default" });
  mermaidReady = true;
}

/* Arricchisce i blocchi (SVG, Mermaid) solo a risposta finita. */
async function finalizeBlocks(root) {
  for (const block of root.querySelectorAll(".codeblock[data-kind]")) {
    const kind = block.dataset.kind;
    if (!kind || block.dataset.done) continue;
    block.dataset.done = "1";
    const code = $(":scope > pre > code", block).textContent;
    if (kind === "svg") {
      const clean = DOMPurify.sanitize(code, { USE_PROFILES: { svg: true, svgFilters: true } });
      if (clean.trim()) {
        const prev = document.createElement("div");
        prev.className = "preview";
        prev.innerHTML = clean;
        block.insertBefore(prev, $(":scope > pre", block));
        block.classList.add("collapsed");
      }
    } else if (kind === "mermaid") {
      try { await loadMermaid(); } catch { block.dataset.done = ""; continue; }
      initMermaid();
      if (!mermaidReady) continue;
      try {
        const { svg } = await mermaid.render("mmd-" + uid(), code);
        const prev = document.createElement("div");
        prev.className = "preview";
        prev.innerHTML = svg;
        block.insertBefore(prev, $(":scope > pre", block));
        block.classList.add("collapsed");
      } catch (e) {
        const prev = document.createElement("div");
        prev.className = "preview katex-error";
        prev.textContent = tr("Diagramma Mermaid non valido: ") + (e.message || e);
        block.insertBefore(prev, $(":scope > pre", block));
      }
    }
  }
}

/* ------------------------------------------------------------------ */
/* Messaggi                                                            */
/* ------------------------------------------------------------------ */

const messagesEl = $("#messages");
/* seguire il testo nuovo: sì finché sei in fondo; appena scorri in su, la chat resta dove l'hai messa
   (prima bastava non allontanarsi più di 120 px tra un aggiornamento e l'altro per essere riportati giù) */
let followChat = true, lastScrollTop = 0;
const scrollBottom = () => { followChat = true; messagesEl.scrollTop = messagesEl.scrollHeight; lastScrollTop = messagesEl.scrollTop; };
messagesEl.addEventListener("wheel", (e) => { if (e.deltaY < 0 && !e.ctrlKey) followChat = false; }, { passive: true });
messagesEl.addEventListener("keydown", (e) => { if (["PageUp", "ArrowUp", "Home"].includes(e.key)) followChat = false; });
messagesEl.addEventListener("scroll", () => {
  const top = messagesEl.scrollTop;
  if (top < lastScrollTop - 2) followChat = false;          // barra trascinata, touchpad, tastiera
  if (messagesEl.scrollHeight - top - messagesEl.clientHeight < 40) followChat = true;   // tornato in fondo
  lastScrollTop = top;
}, { passive: true });

function messageEl(m, index) {
  const el = document.createElement("div");
  el.className = `msg ${m.role}`;
  el.dataset.index = index;
  el.innerHTML = `<div class="bubble"></div><div class="meta"></div>`;
  fillMessage(el, m, false);
  return el;
}

/* corpo di una risposta: ragionamento, passaggi degli strumenti, testo */
// link inventati dal modello a file sul disco (sandbox:/…, file://, /home/…): non si aprono, il file ha già Apri e Salva
const LOCAL_LINK_RE = /\[([^\]\n]+)\]\((?:sandbox:|file:|\/|[A-Za-z]:\\)[^)\n]*\)/g;
// i file creati dentro i passi di un piano, raccolti in fondo alla risposta (i passi di solito sono chiusi)
function planFilesHtml(m) {
  const byName = new Map();
  for (const st of m.steps || []) for (const p of (st.tool === "plan" && st.plan) || [])
    for (const x of p.sub?.steps || []) for (const f of x.images || []) if (f.file) { byName.delete(f.name); byName.set(f.name, f); }
  if (!byName.size) return "";
  return `<div class="plan-files"><b>${tr("File creati")}</b>${outputFilesHtml([...byName.values()].reverse())}</div>`;
}
function contentHtml(m, streaming) {
  let html = "";
  if (m.thinking?.trim()) {
    html += L`<details class="thinking"${streaming && !m.content ? " open" : ""}><summary>Ragionamento</summary><div class="md">${renderMarkdown(m.thinking)}</div></details>`;
  }
  let body = renderMarkdown((m.content || "").replace(FAKE_TOOL_RE, "\n\n").replace(LOCAL_LINK_RE, "**$1**"));
  if (m.steps?.length) {
    body = body.replace(/<p>\s*KXTOOL(\d+)KX\s*<\/p>|KXTOOL(\d+)KX/g, (_, a, b) => stepHtml(m.steps[+(a ?? b)], +(a ?? b)));
  }
  if (streaming && m.waitNote && !m.content && !m.thinking?.trim() && !m.steps?.length) html += `<div class="wait-note">${esc(m.waitNote)}</div>`;
  html += `<div class="md${streaming ? " typing" : ""}">${body}</div>`;
  if (!streaming) html += planFilesHtml(m);
  if (m.error) html += `<div class="error">⚠ ${esc(m.error)}</div>`;
  return html;
}

const speed = (o) => o?.stats?.eval_count && o?.stats?.eval_duration ? ` · ${(o.stats.eval_count / (o.stats.eval_duration / 1e9)).toFixed(1)} tok/s` : "";

function fillMessage(el, m, streaming) {
  // streaming: false | true (risposta principale) | "alt" (confronto)
  const bubble = $(".bubble", el);
  let html = "";
  if (m.role === "user") {
    for (const a of m.attachments || []) {
      if (a.mime?.startsWith("image/")) html += `<img class="attached" src="data:${a.mime};base64,${a.data}" alt="${esc(a.name)}">`;
    }
    if (m.ide) html += `<span class="pdf-chip ide-chip" title="${esc(m.ide.path)}">⧉ ${esc(ideLabel(m.ide))}</span>`;
    if (m.pdf) html += L`<button class="pdf-chip" data-pdfgo="${m.pdf.page}" data-path="${esc(m.pdf.path || "")}" title="Torna a questa pagina">📄 ${esc(m.pdf.name)} · pag. ${m.pdf.page}</button>`;
  }
  if (m.alt) {
    html += `<div class="compare"><div class="col"><div class="col-head">${esc(m.model || "")}${speed(m)}</div>${contentHtml(m, streaming === true)}</div>` +
      L`<div class="col"><div class="col-head">${esc(mname(m.alt.model))}${speed(m.alt)}<button data-mact="drop-alt" title="Chiudi il confronto">✕</button><button data-mact="use-alt" title="Tieni questa risposta">Usa questa</button></div>${contentHtml(m.alt, streaming === "alt")}</div></div>`;
  } else {
    html += contentHtml(m, !!streaming);
  }
  if (streaming && bubble.firstChild) {
    // mentre arriva la risposta si aggiorna solo ciò che è cambiato: niente sfarfallio, e i clic su ▸ Ragionamento
    // o sui passi del piano non si perdono (prima la casella veniva ricreata a ogni frame, sotto il mouse)
    const tpl = document.createElement("div");
    tpl.innerHTML = html;
    morphChildren(bubble, tpl);
  } else bubble.innerHTML = html;
  // i riquadri aperti o chiusi a mano restano così anche se la risposta si ridisegna mentre arriva
  if (el._open) for (const [d, k] of detailsKeys(bubble)) {
    const v = el._open.get(k);
    if (v !== undefined) d.open = v;
  }

  const meta = $(".meta", el);
  if (streaming) { meta.innerHTML = ""; return; }
  const parts = [];
  if (m.role === "assistant") {
    if (m.model && !m.alt) parts.push(`<span title="${esc(m.model)}">${esc(mname(m.model))}${speed(m)}</span>`);
    if (m.stopped) parts.push(`<span>interrotta</span>`);
    parts.push(L`<button data-mact="copy">Copia</button><button data-mact="speak">${speaking === m ? tr("■ Ferma") : tr("🔊 Leggi")}</button><button data-mact="regen">Rigenera</button><button data-mact="compare" title="Fai la stessa domanda a un altro modello">⇄ Confronta</button>`);
  } else {
    parts.push(L`<button data-mact="copy">Copia</button><button data-mact="edit">Modifica</button>`);
  }
  parts.push(L`<button data-mact="delete">Elimina</button>`);
  meta.innerHTML = parts.join("");
  finalizeBlocks(bubble);
  decorateVersions(bubble, m);
}

// la chiave di un riquadro: l'inizio del suo titolo (senza le icone di stato, che cambiano) e quante volte è già
// comparso prima; così non si confonde quando sopra appare un riquadro nuovo (ragionamento, passo)
/* aggiorna "from" perché diventi uguale a "to" toccando solo i nodi diversi */
function morphChildren(from, to) {
  const a = [...from.childNodes], b = [...to.childNodes];
  for (let i = 0; i < b.length; i++) {
    const x = a[i], y = b[i];
    if (!x) { from.appendChild(y); continue; }
    if (x.nodeType !== y.nodeType || x.nodeName !== y.nodeName) { from.replaceChild(y, x); continue; }
    if (x.nodeType === 1 && !(x instanceof HTMLDetailsElement) && x.isEqualNode(y)) continue;
    if (x.nodeType !== 1) { if (x.nodeValue !== y.nodeValue) x.nodeValue = y.nodeValue; continue; }
    // stesso elemento: attributi, poi figli. Un <details> tiene l'apertura scelta a mano; cambia da solo solo
    // quando cambia quella prevista (un passo che parte si apre, il ragionamento si chiude quando arriva la risposta)
    const tplOpen = y.hasAttribute("open");
    for (const at of [...x.attributes]) if (!y.hasAttribute(at.name) && at.name !== "open") x.removeAttribute(at.name);
    for (const at of [...y.attributes]) if (at.name !== "open" && x.getAttribute(at.name) !== at.value) x.setAttribute(at.name, at.value);
    if (x instanceof HTMLDetailsElement && x._tplOpen !== tplOpen) {
      x.open = tplOpen;   // le scelte fatte a mano le rimette poi el._open
      x._tplOpen = tplOpen;
    }
    morphChildren(x, y);
  }
  for (let i = a.length - 1; i >= b.length; i--) a[i].remove();
}
function detailsKeys(bubble) {
  const seen = new Map();
  return [...bubble.querySelectorAll("details")].map((d) => {
    const t = ($(":scope > summary", d)?.textContent || "").replace(/^[\s○✱✓✗■]+/, "").slice(0, 24);
    const n = seen.get(t) || 0;
    seen.set(t, n + 1);
    return [d, t + "#" + n];
  });
}
document.addEventListener("click", (e) => {
  const sum = e.target.closest("summary");
  const d = sum?.parentElement;
  if (!(d instanceof HTMLDetailsElement) || e.target.closest("a, button")) return;
  const msgEl = d.closest(".msg"), bubble = d.closest(".bubble");
  if (!msgEl || !bubble) return;
  const k = detailsKeys(bubble).find(([x]) => x === d)?.[1];
  if (k) (msgEl._open ||= new Map()).set(k, !d.open);   // il clic sta per aprirlo o chiuderlo
}, true);

function hostOf(u) { try { return new URL(u).hostname; } catch { return u; } }

const PLAN_ICON = { todo: "○", running: "✱", done: "✓", error: "✗", stopped: "■" };
function planStepHtml(st) {
  const items = st.plan || [];
  const done = items.filter((p) => p.status === "done").length;
  const running = st.code === undefined;
  const word = st.kind === "doc" ? tr("parti") : tr("passi");
  const status = running ? L`${done} di ${items.length} ${word}` : st.code ? L`interrotto · ${done} di ${items.length}`
    : `${items.length} ${word} ` + (st.kind === "doc" ? tr("completate") : tr("completati"));
  const head = st.kind === "doc" ? "📄" : st.kind === "papers" ? "📚" : st.kind === "document" || st.title === "Documento" ? "📝" : "📋";
  return `<div class="tool-step plan"><div class="plan-head">${head} <b>${esc(st.title || tr("Piano"))}</b> <span class="muted">${status}</span>` +
    `<div class="plan-goal muted">${esc(st.code_src || "")}</div></div><ol class="plan-list">` +
    items.map((p, n) => {
      const open = p.status === "running" || p.open;
      const body = p.sub ? `<div class="plan-sub">${contentHtml(p.sub, p.status === "running")}</div>` : "";
      return `<li class="plan-item ${p.status}"><details data-plan="${n}"${open ? " open" : ""}><summary>` +
        `<span class="pi-ico">${PLAN_ICON[p.status] || "○"}</span><span class="pi-title">${esc(p.title)}</span>` +
        `<span class="muted small">${p.secs ? p.secs + " s" : p.status === "running" ? tr("in corso…") : ""}</span></summary>` +
        `<div class="plan-brief"><b>${st.kind === "doc" ? tr("Cosa fa") : tr("Istruzioni del passo")}:</b> ${esc(p.brief || "")}</div>${body}` +
        (p.error ? `<div class="error">⚠ ${esc(p.error)}</div>` : "") + `</details></li>`;
    }).join("") + `</ol></div>`;
}
// apri/chiudi un passo: la scelta resta anche mentre il riquadro si aggiorna
document.addEventListener("toggle", (e) => {
  const d = e.target;
  if (!(d instanceof HTMLDetailsElement) || d.dataset.plan === undefined) return;
  const msgEl = d.closest(".msg");
  const m = msgEl && state.chat?.messages[+msgEl.dataset.index];
  const st = m?.steps?.findLast((x) => x.tool === "plan" && x.plan?.[+d.dataset.plan]);
  const item = st?.plan[+d.dataset.plan];
  if (item && item.status !== "running") item.open = d.open;
}, true);

function stepHtml(st, idx) {
  if (!st) return "";
  if (st.tool === "plan") return planStepHtml(st);
  if (st.tool === "image") {
    const head = L`🎨 Il modello ha generato un'immagine`;
    const prompt = L`<div class="img-prompt" title="Prompt usato">${esc(st.code_src || "")}</div>`;
    if (st.image) {
      const src = encodeURI("file://" + st.image.path);
      const show = window.studioloFileSrc ? window.studioloFileSrc(st.image.path) : src;   // VS Code: niente file://
      return `<div class="tool-step image"><div class="img-head">${head} <span class="muted">${st.image.secs} s · seed ${st.image.seed}</span>` +
        L`<span class="img-actions"><button data-img="save" data-path="${esc(st.image.path)}">Salva</button>` +
        L`<a href="${src}" title="Apri nel visualizzatore">Apri</a></span></div>` +
        `<a class="img-link" href="${src}"><img src="${show}" alt="${esc(st.code_src || "")}"></a>${prompt}</div>`;
    }
    if (st.code !== undefined) return L`<div class="tool-step image"><div class="img-head">🎨 Generazione non riuscita <span class="muted">${esc(st.error || "")}</span></div>${prompt}</div>`;
    const pct = st.progress ? Math.round(100 * st.progress[0] / st.progress[1]) : 0;
    const label = st.progress ? `passo ${st.progress[0]}/${st.progress[1]}` : tr("carico il modello…");
    return L`<div class="tool-step image"><div class="img-head">🎨 Genero l'immagine… <span class="muted">${label}</span></div>` +
      `<div class="img-progress"><div style="width:${pct}%"></div></div>${prompt}</div>`;
  }
  if (st.tool === "memory") return L`<div class="tool-step memory">🧠 Ricordato: «${esc(st.code_src)}»</div>`;
  if (st.tool === "mcp") return mcpStepHtml(st);
  if (st.tool === "translate") {
    const pct = st.progress ? Math.round(100 * st.progress[0] / st.progress[1]) : 0;
    const status = st.code === undefined ? (st.progress ? `${pct}%` : tr("leggo il documento…")) : st.code === 0 ? "✓" : "✗ " + esc(st.error || "");
    return L`<div class="tool-step translate"><div class="img-head">🌐 Traduzione di «${esc(st.code_src)}» in ${esc(st.lang || "")} <span class="muted">${status}</span></div>` +
      (st.code === undefined ? `<div class="img-progress"><div style="width:${pct}%"></div></div>` : "") + `${outputFilesHtml(st.images)}</div>`;
  }
  if (st.tool === "ask") {
    const ans = st.answer ? `<span class="ask-answer">${mathText(st.answer)}</span>`
      : st.code === undefined ? L`<span class="muted">aspetto la tua risposta…</span>` : L`<span class="muted">nessuna risposta</span>`;
    return `<div class="tool-step ask-step"><span class="ask-q">❓ ${mathText(st.code_src)}</span>${ans}</div>`;
  }
  if (st.tool === "web") {
    const items = (st.results || []).map((r) => `<li><a href="${esc(r.url)}" title="${esc(r.url)}">${esc(r.title || r.url)}</a><small>${esc(hostOf(r.url))} · ${esc((r.snippet || "").slice(0, 200))}</small></li>`).join("");
    const status = st.code === undefined ? tr("cerco…") : st.error ? tr("errore:") + " " + esc(st.error) : st.results?.length ? L`${st.results.length} risultati${st.via ? " · " + esc(st.via) : ""}` : tr("nessun risultato");
    return L`<div class="tool-step"><details><summary>🌐 Il modello ha cercato su internet: «${esc(st.code_src)}» <span class="muted">${status}</span></summary>${items ? `<ol>${items}</ol>` : ""}</details></div>`;
  }
  if (st.tool === "page") {
    const r = st.results?.[0];
    const status = st.code === undefined ? tr("leggo…") : st.error ? tr("non riuscita: ") + esc(st.error) : "letta";
    return L`<div class="tool-step memory">📄 Il modello ha letto&nbsp;<a href="${esc(r?.path || st.code_src)}" title="${esc(st.code_src)}">${esc(r?.title || st.code_src)}</a>&nbsp;<span class="muted">${status}</span></div>`;
  }
  if (st.tool === "fs") return fsStepHtml(st, idx);
  if (st.tool === "research") return researchStepHtml(st);
  if (st.tool === "doc") {
    const status = st.code === undefined ? "…" : st.error ? esc(st.error) : "";
    if (st.fn === "read_document_pages")
      return L`<div class="tool-step memory">📄 Il modello ha riletto&nbsp;<b>pag. ${esc(st.code_src)}</b>&nbsp;di «${esc(st.doc || "")}» <span class="muted">${status}</span></div>`;
    const items = (st.results || []).map((r) => `<li><b>${r.doc && r.doc !== st.doc ? esc(r.doc) + ", " : ""}pag. ${r.page}</b><small>${esc(r.snippet.slice(0, 200))}…</small></li>`).join("");
    const pres = (st.presence || []).map((p) => `<li>${esc(p.replace(/^- /, ""))}</li>`).join("");
    return L`<div class="tool-step"><details><summary>🔎 Il modello ha cercato in «${esc(st.doc || "")}»: «${esc(st.code_src)}» <span class="muted">${status || (st.results?.length ? st.results.length + " " + tr("pagine") : tr("nessuna pagina"))}</span></summary>${items ? `<ol>${items}</ol>` : ""}` +
      (pres ? L`<div class="muted small">Dove compaiono:</div><ul>${pres}</ul>` : "") + `</details></div>`;
  }
  if (st.tool === "notes") {
    const items = (st.results || []).map((r) => {
      const name = r.path.split("/").pop();
      return `<li><a href="file://${encodeURI(r.path)}${r.page ? "#page=" + r.page : ""}" title="${esc(r.path)}">${esc(name)}${r.page ? ` · pag. ${r.page}` : ""}</a><small>${esc(r.snippet.replace(/\s+/g, " ").slice(0, 200))}…</small></li>`;
    }).join("");
    const status = st.code === undefined ? tr("cerco…") : st.results?.length ? L`${st.results.length} risultati` : tr("nessun risultato");
    return L`<div class="tool-step"><details><summary>📚 Il modello ha cercato negli appunti: «${esc(st.code_src)}» <span class="muted">${status}</span></summary>${items ? `<ol>${items}</ol>` : ""}</details></div>`;
  }
  const status = st.code === undefined ? tr("in esecuzione…") : st.code === 0 ? "✓" : L`✗ codice ${st.code}`;
  const code = hljs.highlight(st.code_src || "", { language: "python", ignoreIllegals: true }).value;
  const out = esc(st.output || "");
  const imgs = (st.images || []).filter((i) => i.src).map((i) => `<img src="${i.src}" alt="${esc(i.name)}">`).join("");
  return L`<div class="tool-step"><details${st.code === undefined ? " open" : ""}><summary>🐍 Il modello ha eseguito Python <span class="muted">${status}</span></summary>` +
    `<pre><code class="hljs">${code}</code></pre>` + (out ? `<pre class="tool-out">${out}</pre>` : "") +
    `</details>${imgs ? `<div class="tool-imgs">${imgs}</div>` : ""}${outputFilesHtml(st.images)}</div>`;
}

// file creati dal codice (Word, Excel, PowerPoint, PDF…): Apri con il programma predefinito, o Salva dove vuoi
const FILE_ICON = { docx: "📝", odt: "📝", xlsx: "📊", ods: "📊", csv: "📊", tsv: "📊", pptx: "📽", odp: "📽", pdf: "📕" };
function outputFilesHtml(items) {
  const files = (items || []).filter((i) => i.file);
  if (!files.length) return "";
  const kb = (n) => (n > 1e6 ? (n / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1e3)) + " KB");
  return `<div class="out-files">` + files.map((f) => `<div class="out-file"><span>${FILE_ICON[f.name.split(".").pop().toLowerCase()] || "📄"} <b>${esc(f.name)}</b> <small class="muted">${kb(f.size)}</small></span>` +
    L`<button data-outf="open" data-path="${esc(f.file)}">Apri</button><button data-outf="save" data-path="${esc(f.file)}">Salva…</button></div>`).join("") + `</div>`;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-outf]");
  if (b) send(b.dataset.outf === "open" ? "open_output" : "save_output", { path: b.dataset.path });
});

function renderChat() {
  if (typeof closeArtifact === "function" && !$("#artifact").hidden) closeArtifact();
  messagesEl.innerHTML = "";
  const chat = state.chat;
  $("#chat-title").textContent = chat?.title || "";
  $("#mode-select").value = allAgents()[chat?.mode] ? chat.mode : "generale";
  renderWorkdir();
  updateCtx();
  if (typeof renderDocPrompts === "function") renderDocPrompts();
  if (!chat || !chat.messages.length) {
    messagesEl.innerHTML = emptyHtml();
    renderChatList();
    return;
  }
  chat.messages.forEach((m, i) => messagesEl.appendChild(messageEl(m, i)));
  placeCompactMark();
  scrollBottom();
  renderChatList();
}

function newChat() {
  // in VS Code la cartella di partenza è quella aperta nell'editor
  const wd = window.STUDIOLO_WORKSPACE || state.chat?.workdir || state.settings?.last_workdir;
  state.chat = { id: uid(), title: "", model: $("#model-select").value || state.settings.model,
    mode: $("#mode-select").value || state.settings.mode || "generale", messages: [] };
  // l'agente resta sulla stessa cartella (le conferme "sempre" invece ripartono da zero)
  if (wd) state.chat.workdir = wd;
  renderChat();
  $("#input").focus();
}

function saveChat() {
  if (state.chat && state.chat.messages.length) send("save_chat", { chat: state.chat });
}

// gemma 4 a volte, dopo uno strumento, scrive il ragionamento nel testo ("thought\n…<channel|>") invece che a parte:
// lo si rimette nel ragionamento
const LEAK_RE = /(^|\n)(?:<\|channel>)?thought\n([\s\S]*?)<channel\|>/g;
function unleakThought(m) {
  m.content = m.content.replace(LEAK_RE, (_, pre, th) => { m.thinking = (m.thinking || "") + th; return pre; });
}

function apiMessages(upto) {
  let sys = (state.settings.system_prompt || "").trim() || DEFAULT_SYSTEM;
  if ($("#tools-toggle").checked) sys += TOOLS_HINT;
  if ($("#notes-toggle").checked) sys += NOTES_HINT;
  if (imagesOn()) sys += IMAGES_HINT;
  if ($("#web-toggle").checked) sys += WEB_HINT;
  if ($("#ask-toggle").checked) sys += ASK_HINT;
  if ($("#plan-toggle").checked) sys += PLAN_HINT;
  if (agentOn()) sys += AGENT_HINT(state.chat.workdir);
  if (conv.on) sys += VOICE_HINT;
  sys += `\n- Oggi è ${new Date().toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}.`;
  sys += agentProfile(state.chat.mode)?.prompt || "";
  sys += `\n- Hai lo strumento save_memory: usalo quando l'utente ti chiede di ricordare qualcosa o ti dice un fatto stabile su di sé.`;
  if (state.memories.length) sys += "\n\nCose che sai sull'utente (ricordi salvati):\n" + state.memories.map((m) => "- " + m.text).join("\n");
  // 📝 chat compattata: i messaggi prima del taglio arrivano come riassunto
  const cp = compactInfo();
  let list = state.chat.messages.slice(0, upto);
  if (cp && cp.upto <= (upto ?? state.chat.messages.length)) {
    // l'inizio (la richiesta originale) resta intero; la parte in mezzo arriva come riassunto
    const head = cp.head || 0;
    list = [...state.chat.messages.slice(0, head), ...state.chat.messages.slice(cp.upto, upto)];
    sys += "\n\nRIASSUNTO DELLA PARTE CENTRALE DELLA CONVERSAZIONE. Ricevi interi " +
      (head ? "i primi messaggi (la richiesta iniziale dell'utente) e " : "") + "gli ultimi messaggi; quelli in mezzo sono stati " +
      "compattati per fare spazio e questa è la tua memoria di quella parte, usala come se li avessi letti:\n" + cp.summary;
  }
  const out = [{ role: "system", content: sys }];
  // le immagini allegate vanno al modello solo nell'ultimo messaggio che ne ha: ognuna costa contesto e memoria
  // della scheda video a ogni domanda, e in una chat lunga anche due immagini bastano a esaurirla (gemma4:26b con
  // 12 GB e 40k di contesto); il modello ne ha già scritto nelle sue risposte
  const imgMsgs = list.filter((m) => m.role === "user" && (m.attachments || []).some((a) => a.mime?.startsWith("image/")));
  const oldImg = new Set(imgMsgs.slice(0, -1));
  const headCap = (Number(state.settings.num_ctx) || 16384) * 0.12 * 3.5;
  for (const m0 of list) {
    // un messaggio iniziale enorme (es. un file incollato) viene accorciato nel mezzo, per lasciare spazio al resto
    const m = cp && list.indexOf(m0) < (cp.head || 0) && m0.content.length > headCap
      ? { ...m0, content: m0.content.slice(0, headCap * 0.6) + "\n[…parte centrale omessa per spazio…]\n" + m0.content.slice(-headCap * 0.4) } : m0;
    if (m.role === "assistant" && !m.content) continue;
    if (m.role === "assistant") { out.push(...assistantApi(m)); continue; }
    const item = { role: m.role, content: m.content };
    if (m.pdf) item.content = `[L'utente sta guardando la pagina ${m.pdf.page} di ${m.pdf.pages} del PDF «${m.pdf.name}». ` +
      `Testo della pagina:]\n${m.pdf.text || "(nessun testo estraibile: guarda l'immagine della pagina)"}\n[Fine della pagina. Domanda dell'utente:]\n${m.content}`;
    if (m.ide) item.content = ideText(m.ide) + item.content;
    const imgs = (m.attachments || []).filter((a) => a.mime?.startsWith("image/")).map((a) => a.data);
    // l'immagine della pagina solo per l'ultima domanda: le vecchie pagine restano come testo (meno contesto)
    if (m.pdf?.image && m === state.chat.messages.slice(0, upto).filter((x) => x.role === "user").at(-1)) imgs.push(m.pdf.image);
    if (imgs.length && oldImg.has(m0)) item.content = `[${imgs.length} immagine/i allegate qui, già viste: non più inviate per risparmiare memoria]\n` + item.content;
    else if (imgs.length) item.images = imgs;
    out.push(item);
  }
  return out;
}

/* Testo finto che alcuni modelli scrivono imitando la cronologia, invece di chiamare davvero lo strumento */
const FAKE_TOOL_RE = /\n*\[(?:Immagine generata con generate_image|Python eseguito|Ricerca negli appunti|Ricerca su internet|Pagina letta|Ricordo salvato|Domanda all'utente)[^\]]*\]\n*/g;

/* Un messaggio dell'assistente per la cronologia mandata al modello: gli strumenti usati diventano vere
   chiamate (tool_calls + risposta "tool"), non testo, così il modello non impara a scriverli a parole. */
function assistantApi(m) {
  const NAMES = { translate: "translate_document", plan: "create_plan", ask: "ask_user", image: "generate_image", memory: "save_memory", notes: "search_notes", web: "web_search", page: "fetch_url" };
  const msgs = [];
  const parts = (m.content || "").replace(FAKE_TOOL_RE, "\n\n").split(/KXTOOL(\d+)KX/);
  let text = parts[0];
  for (let k = 1; k < parts.length; k += 2) {
    const st = m.steps?.[+parts[k]];
    if (st && st.tool !== "research") {
      const name = st.tool === "mcp" ? mcpKey(st) : st.tool === "fs" ? st.fs : st.tool === "doc" ? st.fn : st.kind === "doc" ? "read_document" : st.kind === "papers" ? "read_documents" : NAMES[st.tool] || "run_python";
      let args, result;
      if (st.tool === "image") {
        args = { prompt: st.code_src, format: st.image?.size || "quadrata" };
        result = st.image ? `Immagine generata e già mostrata all'utente (formato ${st.image.size}, seed ${st.image.seed}).`
          : `Errore nella generazione${st.error ? ": " + st.error : ""}.`;
      } else if (st.tool === "memory") {
        args = { fact: st.code_src }; result = "Ricordo salvato.";
      } else if (st.tool === "mcp") {
        try { args = JSON.parse(st.args || "{}"); } catch { args = {}; }
        let o = st.output || "";
        if (o.length > 2500) o = o.slice(0, 1200) + "\n...\n" + o.slice(-1200);
        result = st.denied ? `L'utente ha rifiutato${st.error ? ": " + st.error : ""}.` : st.error ? `Errore: ${st.error}` : o || "(nessun contenuto)";
      } else if (st.tool === "translate") {
        const f = (st.images || []).find((i) => i.file);
        args = { path: st.path || st.code_src, target_language: st.lang || "" };
        result = f ? `Fatto: file «${f.name}» mostrato all'utente con Apri e Salva.` : `Errore${st.error ? ": " + st.error : ""}.`;
      } else if (st.tool === "ask") {
        args = { question: st.code_src, options: st.options || [] };
        result = st.answer ? `Risposta dell'utente: ${st.answer}` : "L'utente non ha risposto.";
      } else if (st.tool === "web") {
        args = { query: st.code_src };
        result = (st.results || []).map((r, n) => `[${n + 1}] ${r.title}\n${r.url}\n${r.snippet || ""}`).join("\n\n") || "Nessun risultato.";
      } else if (st.tool === "page") {
        // il testo completo non viene salvato: solo l'inizio, per non riempire il contesto
        args = { url: st.code_src };
        result = st.error ? `Impossibile leggere: ${st.error}` : `Titolo: ${st.results?.[0]?.title || ""}\n${st.results?.[0]?.snippet || ""}…`;
      } else if (st.tool === "fs") {
        args = st.fs === "run_command" ? { command: st.code_src } : st.fs === "search_files" ? { pattern: st.code_src }
          : st.fs === "move_files" ? { moves: (st.moves || []).map(([a, b]) => ({ from: a, to: b })) } : { path: st.code_src };
        let o = st.output || "";
        if (o.length > 2500) o = o.slice(0, 1200) + "\n...\n" + o.slice(-1200);
        result = st.denied ? `L'utente ha rifiutato${st.error ? ": " + st.error : ""}.` : st.error ? `Errore: ${st.error}`
          : st.fs === "run_command" ? `exit code ${st.code}\n${o || "(nessun output)"}`
          : ["write_file", "edit_file"].includes(st.fs) ? `Fatto: ${st.code_src}${st.undone ? " (poi annullato dall'utente)" : ""}.`
          : st.fs === "move_files" ? `Fatto: ${(st.moves || []).length} file spostati${st.undone ? " (poi annullato dall'utente: sono tornati come prima)" : ""}.` : o;
      } else if (st.tool === "doc") {
        args = st.fn === "search_document" ? { query: st.code_src, document: st.doc } : { pages: st.code_src, document: st.doc };
        result = st.fn === "search_document"
          ? ((st.results || []).map((r) => `[${r.doc ? "«" + r.doc + "», " : ""}pag. ${r.page}] …${r.snippet}…`).join("\n\n") || "Nessuna pagina trovata.") +
            (st.presence?.length ? "\n\nDOVE COMPAIONO QUESTI NOMI:\n" + st.presence.join("\n") : "")
          : `(Testo delle pagine ${st.code_src} letto allora; per rivederlo richiama read_document_pages.)`;
      } else if (st.tool === "plan" && (st.kind === "doc" || st.kind === "papers")) {
        args = st.kind === "papers" ? { documents: (st.plan || []).slice(0, -1).map((p) => p.doc || p.title.replace(/^Scheda: /, "")) }
          : { document: st.title?.replace(/^Lettura di «|»$/g, "") || "" };
        result = "APPUNTI DI LETTURA:\n\n" + (st.plan || []).map((p, n, all) => {
          let r = (p.sub?.content || "").trim();
          // nelle domande dopo bastano schede e mappa (nel prompt di sistema); la visione d'insieme resta intera
          const max = st.kind === "papers" && n === all.length - 1 ? 8000 : 2500;
          if (r.length > max) r = r.slice(0, max * 0.7) + "\n[…]\n" + r.slice(-max * 0.28);
          return `### ${p.title}\n${r || "(non letta)"}`;
        }).join("\n\n");
      } else if (st.tool === "plan") {
        args = { goal: st.code_src, steps: (st.plan || []).map((p) => ({ title: p.title, brief: p.brief })) };
        result = "RISULTATI DEI PASSI:\n\n" + (st.plan || []).map((p, n) => {
          let r = (p.sub?.content || "").replace(/KXTOOL\d+KX/g, "").trim();
          if (r.length > 3000) r = r.slice(0, 2000) + "\n[…]\n" + r.slice(-900);
          return `### Passo ${n + 1}: ${p.title}\n${r || "(nessun risultato)"}`;
        }).join("\n\n");
      } else if (st.tool === "notes") {
        args = { query: st.code_src };
        result = (st.results || []).map((r, n) => `[${n + 1}] File: ${r.path}${r.page ? ` (pagina ${r.page})` : ""}\n${r.snippet || ""}`).join("\n\n") || "Nessun risultato.";
      } else {
        args = { code: st.code_src };
        let o = st.output || "";
        if (o.length > 1500) o = o.slice(0, 600) + "\n...\n" + o.slice(-800);
        result = `exit code ${st.code ?? 0}\n${o || "(nessun output)"}`;
        const made = (st.images || []).filter((i) => i.file).map((i) => i.name);
        if (made.length) result += `\n[File creati, che l'utente vede con i pulsanti Apri e Salva: ${made.join(", ")}]`;
      }
      msgs.push({ role: "assistant", content: text.trim(), tool_calls: [{ function: { name, arguments: args } }] });
      msgs.push({ role: "tool", tool_name: name, content: result });
      text = "";
    }
    text += parts[k + 1] || "";
  }
  if (text.trim() || !msgs.length) msgs.push({ role: "assistant", content: text.trim() });
  return msgs;
}

function startAssistant() {
  const chat = state.chat;
  const model = $("#model-select").value || state.settings.model;
  chat.model = model;
  const m = { role: "assistant", content: "", thinking: "", steps: [], model, time: Date.now() };
  chat.messages.push(m);
  const index = chat.messages.length - 1;
  const empty = $(".empty", messagesEl);
  if (empty) empty.remove();
  const el = messageEl(m, index);
  fillMessage(el, m, true);
  messagesEl.appendChild(el);
  scrollBottom();
  const rid = uid();
  state.streaming = { rid, index, el, chat: state.chat, pending: false };
  setSending(true);
  const payload = { rid, model, messages: apiMessages(index) };
  payload.think = $("#think-toggle").checked; // sempre esplicito: gemma4 altrimenti ragiona di default
  const tools = [];
  if ($("#tools-toggle").checked) tools.push("python");
  if ($("#notes-toggle").checked) tools.push("notes");
  if (imagesOn()) tools.push("images");
  if ($("#web-toggle").checked) tools.push("web", "web_fetch");
  if ($("#ask-toggle").checked) tools.push("ask");
  if ($("#plan-toggle").checked) tools.push("plan");
  // documenti grandi della chat: quelli dell'ultima domanda si leggono ora, gli altri si consultano con la mappa
  const users = chat.messages.slice(0, index).filter((x) => x.role === "user");
  const docs = users.flatMap((u) => (u.docs || []).map((d) => ({ ...d, fresh: u === users.at(-1) })));
  if (docs.length) payload.docs = docs.filter((d, k) => docs.findLastIndex((x) => x.id === d.id) === k);
  // VS Code: il file aperto si può leggere tutto con read_open_file (nella domanda ce n'è solo una parte)
  const lastIde = users.at(-1)?.ide;
  if (lastIde?.path) { tools.push("open_file"); payload.open_file = lastIde.path; }
  if (agentOn()) {
    tools.push("files");
    payload.workdir = chat.workdir;
  }
  if (String(state.settings.mcp || "").trim()) tools.push("mcp");
  payload.auto = chat.autoApprove || {};
  tools.push("memory");
  payload.tools = tools;
  send("chat", payload);
}

function sendMessage(override) {
  if (state.streaming) {
    if (state.streaming.chat !== state.chat) toast(L`Un'altra chat sta ancora rispondendo («${state.streaming.chat.title || tr("Chat")}»): aspetta che finisca`, 4000);
    return;
  }
  if (state.compacting?.chat === state.chat?.id) {
    // si aspetta il riassunto (pochi secondi), poi parte da solo
    const text = (override ?? $("#input").value);
    toast(tr("Finisco di compattare la chat, poi invio…"), 3000);
    const wait = () => (state.compacting?.chat === state.chat?.id ? setTimeout(wait, 300) : sendMessage(text));
    return wait();
  }
  if ($("#agent-toggle").checked && !state.chat?.workdir) { pickWorkdir(); toast(tr("Prima scegli la cartella su cui lavora l'agente")); return; }
  const input = $("#input");
  let text = (override ?? input.value).trim();
  if (!text && !state.attachments.length) return;
  if (!state.chat) newChat();
  // allegati di testo troppo grandi TUTTI INSIEME per la memoria: i PDF passano alla lettura a parti
  const limit = (Number(state.settings.num_ctx) || 16384) * 0.45;
  const totalTok = state.attachments.reduce((n, a) => n + (a.text !== undefined ? a.text.length / 3.5 : 0), 0);
  // (e se c'è già un documento da leggere a parti, gli altri PDF vanno con lui: si studiano insieme)
  if (totalTok > limit || state.attachments.some((a) => a.doc && a.text === undefined)) {
    const moved = state.attachments.filter((a) => a.doc && a.text !== undefined);
    moved.forEach((a) => delete a.text);
    if (moved.length) toast(L`Gli allegati insieme (~${Math.round(totalTok / 1000)}k token) superano la memoria: ${moved.length > 1 ? tr("ogni documento lo legge un assistente a parte") : tr("lo leggo a parti")}`, 6000);
  }
  for (const a of state.attachments.filter((a) => a.text !== undefined)) {
    text += a.dataPath ? `\n\n${a.text}` : `\n\n**File: ${a.name}**\n\`\`\`\n${a.text}\n\`\`\``;
  }
  const docs = state.attachments.filter((a) => a.doc && a.text === undefined).map((a) => a.doc);
  for (const d of docs) text += L`\n\n📄 **${d.name}** — documento grande (${d.pages} pagine): letto a parti`;
  // solo una schermata, senza domanda: gemma la descrive
  if (!text.trim() && state.attachments.some((a) => a.screen)) text = tr("Cosa c'è in questa schermata? Descrivila in breve e dimmi cosa conta (errori, dati, cosa fare).");
  // il percorso dell'originale, per tradurlo intero con translate_document
  for (const a of state.attachments.filter((a) => a.file)) text += `\n(${tr("file originale")}: \`${a.file}\`)`;
  const attachments = state.attachments.filter((a) => a.mime?.startsWith("image/"))
    .map(({ name, mime, data }) => ({ name, mime, data }));
  const um = { role: "user", content: text, attachments, time: Date.now() };
  if (state.nextAuto) { um.auto = true; state.nextAuto = false; }
  if (docs.length) um.docs = docs;
  const pctx = pdfContextFor();
  if (pctx) um.pdf = pctx;
  const ictx = ideContext();
  if (ictx) um.ide = ictx;
  state.chat.messages.push(um);
  if (!state.chat.title) state.chat.title = text.replace(/\s+/g, " ").slice(0, 60) || tr("Immagine");
  $("#chat-title").textContent = state.chat.title;
  input.value = "";
  autoGrow();
  renderResearchBtn();        // anche il suggerimento della schermata torna quello di sempre
  state.attachments = [];
  renderAttachments();
  const empty = $(".empty", messagesEl);
  if (empty) empty.remove();
  messagesEl.appendChild(messageEl(state.chat.messages.at(-1), state.chat.messages.length - 1));
  saveChat();
  if (state.research) { state.research = false; renderResearchBtn(); startResearch(text); return; }
  startAssistant();
}

/* ---------- 📄 PDF affiancato: pagine a sinistra, domande sulla pagina che stai guardando ---------- */
const pdf = { path: null, name: "", pages: 0, page: 1, zoom: 1, texts: {}, imgs: {}, attach: true, observer: null };
$("#pdf-btn").addEventListener("click", () => send("pdf_study_open"));
function openPdf(msg) {
  Object.assign(pdf, { path: msg.path, name: msg.name, pages: msg.pages, page: 1, texts: {}, imgs: {}, attach: true });
  $("#pdf-name").textContent = msg.title && !/^untitled$/i.test(msg.title) ? msg.title : msg.name;
  $("#pdf-name").title = msg.path;
  $("#pdf-total").textContent = msg.pages;
  $("#pdf-page").max = msg.pages;
  const box = $("#pdf-pages");
  box.innerHTML = Array.from({ length: msg.pages }, (_, i) =>
    `<div class="pdf-page" data-n="${i + 1}"><div class="pdf-ph">pagina ${i + 1}</div></div>`).join("");
  $("#pdfpane").hidden = false;
  pdf.observer?.disconnect();
  const goto = pdf.goto; pdf.goto = null;
  if (goto) setTimeout(() => setPdfPage(goto), 50);
  // le pagine si disegnano solo quando stanno per comparire
  pdf.observer = new IntersectionObserver((ents) => {
    for (const e of ents) if (e.isIntersecting) loadPdfPage(+e.target.dataset.n);
    pdfCurrentFromScroll();
  }, { root: box, rootMargin: "600px 0px" });
  box.querySelectorAll(".pdf-page").forEach((el) => pdf.observer.observe(el));
  loadPdfPage(1);
  setPdfPage(1, false);
  renderPdfBar();
}
function loadPdfPage(n) {
  if (pdf.imgs[n] || n < 1 || n > pdf.pages) return;
  pdf.imgs[n] = "loading";
  send("pdf_study_page", { path: pdf.path, page: n, dpi: 110 });
}
function pdfPageArrived(msg) {
  if (msg.path !== pdf.path) return;
  const el = $(`.pdf-page[data-n="${msg.page}"]`, $("#pdf-pages"));
  if (msg.error) { pdf.imgs[msg.page] = null; if (el) el.innerHTML = L`<div class="pdf-ph">errore: ${esc(msg.error)}</div>`; return; }
  pdf.imgs[msg.page] = msg.data;
  if (el) el.innerHTML = `<img src="data:image/png;base64,${msg.data}" alt="pagina ${msg.page}">`;
}
function setPdfPage(n, scroll = true) {
  n = Math.max(1, Math.min(pdf.pages, n));
  pdf.page = n;
  $("#pdf-page").value = n;
  if (scroll) $(`.pdf-page[data-n="${n}"]`, $("#pdf-pages"))?.scrollIntoView({ block: "start" });
  if (pdf.texts[n] === undefined) { pdf.texts[n] = null; send("pdf_study_text", { path: pdf.path, page: n }); }
  loadPdfPage(n);
  renderPdfBar();
}
function pdfCurrentFromScroll() {
  const box = $("#pdf-pages"), mid = box.getBoundingClientRect().top + box.clientHeight / 3;
  for (const el of box.querySelectorAll(".pdf-page")) {
    const r = el.getBoundingClientRect();
    if (r.top <= mid && r.bottom > mid) { const n = +el.dataset.n; if (n !== pdf.page) setPdfPage(n, false); break; }
  }
}
$("#pdf-pages").addEventListener("scroll", () => { clearTimeout(pdf.t); pdf.t = setTimeout(pdfCurrentFromScroll, 120); });
function renderPdfBar() {
  const bar = $("#pdf-bar");
  if (!pdf.path) { bar.hidden = true; return; }
  bar.hidden = false;
  bar.innerHTML = L`<label class="switch-mini"><input type="checkbox" ${pdf.attach ? "checked" : ""}> 📄 Includi la <b>pagina ${pdf.page}</b> di ${esc(pdf.name)} nella domanda</label>` +
    L`<span class="muted">(testo e immagine della pagina: il modello vede anche formule e figure)</span>`;
  $("input", bar).addEventListener("change", (e) => { pdf.attach = e.target.checked; });
}
function closePdf() {
  pdf.observer?.disconnect();
  Object.assign(pdf, { path: null, pages: 0, texts: {}, imgs: {} });
  $("#pdfpane").hidden = true;
  $("#pdf-pages").innerHTML = "";
  renderPdfBar();
}
$("#pdfpane").addEventListener("click", (e) => {
  const b = e.target.closest("[data-pdf]");
  if (!b) return;
  switch (b.dataset.pdf) {
    case "prev": setPdfPage(pdf.page - 1); break;
    case "next": setPdfPage(pdf.page + 1); break;
    case "zin": case "zout":
      pdf.zoom = Math.min(3, Math.max(0.5, pdf.zoom * (b.dataset.pdf === "zin" ? 1.2 : 1 / 1.2)));
      $("#pdf-pages").style.setProperty("--pdf-zoom", pdf.zoom);
      setPdfPage(pdf.page);
      break;
    case "text": {
      const box = $("#pdf-pages"), on = box.classList.toggle("show-text");
      b.classList.toggle("on", on);
      const el = $(`.pdf-page[data-n="${pdf.page}"]`, box);
      if (on && el && pdf.texts[pdf.page] != null) el.insertAdjacentHTML("beforeend", `<pre class="pdf-text">${esc(pdf.texts[pdf.page] || tr("(nessun testo: pagina scansionata)"))}</pre>`);
      if (!on) box.querySelectorAll(".pdf-text").forEach((x) => x.remove());
      break;
    }
    case "close": closePdf(); break;
  }
});
$("#pdf-page").addEventListener("change", (e) => setPdfPage(+e.target.value));
// il contesto della pagina viene aggiunto al messaggio dell'utente (testo + immagine), senza riempire la chat
function pdfContextFor() {
  if (!pdf.path || !pdf.attach) return null;
  return { name: pdf.name, path: pdf.path, page: pdf.page, pages: pdf.pages, text: pdf.texts[pdf.page] || "",
    image: typeof pdf.imgs[pdf.page] === "string" && pdf.imgs[pdf.page] !== "loading" ? pdf.imgs[pdf.page] : null };
}
$(".pdf-resize").addEventListener("pointerdown", (e) => {
  e.preventDefault();
  const panel = $("#pdfpane");
  const startX = e.clientX, startW = panel.getBoundingClientRect().width;
  document.body.classList.add("resizing");
  e.target.setPointerCapture?.(e.pointerId);
  const move = (ev) => { panel.style.width = Math.min(innerWidth * 0.7, Math.max(300, startW + (ev.clientX - startX))) + "px"; };
  const up = () => {
    document.body.classList.remove("resizing");
    for (const [t, f] of [["pointermove", move], ["pointerup", up], ["pointercancel", up]]) e.target.removeEventListener(t, f);
  };
  e.target.addEventListener("pointermove", move);
  e.target.addEventListener("pointerup", up);
  e.target.addEventListener("pointercancel", up);
});

/* ---------- ⧉ pannello laterale: app e grafici interattivi (blocchi html/svg) ---------- */
const art = { block: null, code: "", lang: "html" };
// dentro l'anteprima: gli errori JavaScript arrivano al pannello, che li mostra e li può mandare a gemma
const ART_SPY = `<script>(function(){var n=0;function s(t){if(n++<20)parent.postMessage({artError:String(t).slice(0,600)},"*");}
window.addEventListener("error",function(e){s(e.message+(e.lineno?" (riga "+e.lineno+")":""));});
window.addEventListener("unhandledrejection",function(e){s("Promise rifiutata: "+(e.reason&&e.reason.message||e.reason));});
var ce=console.error;console.error=function(){s([].map.call(arguments,String).join(" "));return ce.apply(console,arguments);};})();<\/script>`;
function artifactDoc(code, lang) {
  if (lang === "svg" || /^\s*(<\?xml[^>]*>\s*)?<svg[\s>]/.test(code))
    return `<!doctype html><html><body style="margin:0;display:grid;place-items:center;min-height:100vh;background:#fff">${code}</body></html>`;
  if (!/<html[\s>]|<!doctype/i.test(code)) return `<!doctype html><html><head><meta charset="utf-8">${ART_SPY}</head><body>${code}</body></html>`;
  // lo spione va prima degli script della pagina: dopo <head>, o dopo <html>, o dopo il doctype
  for (const re of [/<head[^>]*>/i, /<html[^>]*>/i, /<!doctype[^>]*>/i]) {
    const m = code.match(re);
    if (m) return code.slice(0, m.index + m[0].length) + ART_SPY + code.slice(m.index + m[0].length);
  }
  return ART_SPY + code;
}
const artErrors = [];
function showArtErrors() {
  const bar = $("#art-errors");
  bar.hidden = !artErrors.length;
  if (!artErrors.length) return;
  $(".ae-text", bar).textContent = (artErrors.length === 1 ? tr("Errore nella pagina: ") : L`${artErrors.length} errori nella pagina. Il primo: `) + artErrors[0];
}
function resetArtErrors() { artErrors.length = 0; showArtErrors(); }
// la pagina va nel riquadro come indirizzo data: (e non srcdoc): solo così WebKit fa vedere allo spione il testo
// degli errori invece di un generico "Script error."; il riquadro resta isolato (sandbox senza allow-same-origin)
function loadArt(code) {
  resetArtErrors();
  $("#art-frame").src = "data:text/html;charset=utf-8," + encodeURIComponent(artifactDoc(code, art.lang));
}
window.addEventListener("message", (e) => {
  if (e.source !== $("#art-frame").contentWindow || typeof e.data?.artError !== "string") return;
  if (!artErrors.includes(e.data.artError)) artErrors.push(e.data.artError);
  showArtErrors();
});
// 🔧 correzione automatica: se l'app appena scritta va in errore all'apertura, gemma riceve l'errore e corregge da
// sola, al massimo autofixMax() volte di fila (il conto riparte quando scrivi tu)
const AUTOFIX_WAIT = 2500;
const autofixMax = () => Number(state.settings.autofix_max ?? state.defaults?.autofix_max ?? 2);
const AUTOFIX_TAG = "🔧 Correzione automatica";
function autofixText(errs) {
  return `${tr(AUTOFIX_TAG)} — ${tr("nell'anteprima il browser segnala questi errori:")}\n` + errs.map((x) => "- " + x).join("\n") + "\n" +
    tr("Correggi la causa partendo dall'ultima versione del codice, senza riscriverlo da capo e senza perdere quello che già funziona.");
}
function watchAutofix(blk) {
  const chat = state.chat;
  if (!chat || state.settings.preview_autofix === false || conv.on) return;
  const done = chat.messages.slice().reverse().findIndex((m) => m.role === "user" && !m.auto);
  const streak = done < 0 ? 0 : chat.messages.slice(chat.messages.length - done).filter((m) => m.role === "user" && m.auto).length;
  setTimeout(() => {
    if (state.chat !== chat || state.streaming || art.block !== blk || !artErrors.length || $("#input").value.trim()) return;
    if (streak >= autofixMax()) { toast(tr("L'anteprima ha ancora errori: guarda la barra rossa e decidi tu come procedere"), 6000); return; }
    const errs = [...artErrors];
    resetArtErrors();
    state.nextAuto = true;
    sendMessage(autofixText(errs));
    state.nextAuto = false;
  }, AUTOFIX_WAIT);
}
$("#art-errors").addEventListener("click", (e) => {
  const b = e.target.closest("[data-ae]");
  if (!b) return;
  if (b.dataset.ae === "send") {
    const inp = $("#input");
    inp.value = tr("Nell'anteprima il browser segnala questi errori:") + "\n" + artErrors.map((x) => "- " + x).join("\n") + "\n" +
      tr("Correggi la causa partendo dall'ultima versione del codice, senza riscriverlo da capo e senza perdere quello che già funziona.") +
      (inp.value.trim() ? "\n\n" + inp.value : "");
    inp.dispatchEvent(new Event("input"));
    inp.focus();
  }
  resetArtErrors();
});
function openArtifact(block) {
  art.block = block;
  art.code = $(":scope > pre > code", block).textContent;
  art.lang = block.dataset.kind === "svg" ? "svg" : "html";
  const t = art.code.match(/<title>([^<]*)<\/title>/i)?.[1] || (art.lang === "svg" ? tr("Disegno SVG") : tr("App HTML"));
  $("#art-title").textContent = t;
  loadArt(art.code);
  $("#art-code code").innerHTML = hl(art.code, art.lang === "svg" ? "xml" : "html");
  setArtView("view");
  $("#artifact").hidden = false;
  document.querySelectorAll(".codeblock.in-panel").forEach((b) => b.classList.remove("in-panel"));
  block.classList.add("in-panel");
}
function setArtView(v) {
  for (const b of document.querySelectorAll("#artifact .seg button")) b.classList.toggle("on", b.dataset.art === v);
  $("#art-frame").hidden = v !== "view";
  $("#art-code").hidden = v !== "code";
}
function closeArtifact() {
  $("#artifact").hidden = true;
  $("#art-frame").removeAttribute("src");
  art.block?.classList.remove("in-panel");
  art.block = null;
}
$("#artifact").addEventListener("click", (e) => {
  const b = e.target.closest("[data-art]");
  if (!b) return;
  switch (b.dataset.art) {
    case "view": case "code": setArtView(b.dataset.art); break;
    case "reload": loadArt(art.code); setArtView("view"); break;
    case "wide": {      // dopo un trascinamento la larghezza scelta a mano vincerebbe su ⇔: la si toglie
      const p = $("#artifact"), dragged = !!p.style.width;
      p.style.width = "";
      p.classList.toggle("wide", dragged || !p.classList.contains("wide"));
      break;
    }
    case "save": send("save_file", { name: ($("#art-title").textContent.replace(/[^\w\- àèéìòù]+/g, "").trim() || "app") + (art.lang === "svg" ? ".svg" : ".html"), data: art.code }); break;
    case "close": closeArtifact(); break;
  }
});
// quando modifichi il codice (✎) del blocco aperto, il pannello si aggiorna
function artifactSync(block, text) {
  if (art.block !== block || $("#artifact").hidden) return;
  art.code = text;
  loadArt(text);
  $("#art-code code").innerHTML = hl(text, art.lang === "svg" ? "xml" : "html");
}
// bordo trascinabile (il selettore va preciso: anche il pannello del PDF ha un bordo .art-resize, che viene prima)
$("#artifact .art-resize").addEventListener("pointerdown", (e) => {
  e.preventDefault();             // niente selezione del testo (o del codice) mentre si trascina
  const panel = $("#artifact"), grip = e.currentTarget;
  const startX = e.clientX, startW = panel.getBoundingClientRect().width;
  panel.classList.add("dragging");
  document.body.classList.add("resizing");
  grip.setPointerCapture?.(e.pointerId);
  const move = (ev) => { panel.style.width = Math.min(innerWidth * 0.8, Math.max(320, startW + (startX - ev.clientX))) + "px"; panel.classList.remove("wide"); };
  const up = () => {
    panel.classList.remove("dragging"); document.body.classList.remove("resizing");
    for (const [t, f] of [["pointermove", move], ["pointerup", up], ["pointercancel", up]]) grip.removeEventListener(t, f);
  };
  grip.addEventListener("pointermove", move);
  grip.addEventListener("pointerup", up);
  grip.addEventListener("pointercancel", up);
});

/* ---------- 🔬 ricerca approfondita (research.py) ---------- */
function renderResearchBtn() {
  $("#research-btn").classList.toggle("on", !!state.research);
  $("#input").placeholder = state.research ? tr("Cosa vuoi approfondire? Il modello cerca, legge le fonti e scrive un rapporto…")
    : $("#input").clientWidth < 560 ? tr("Scrivi un messaggio…") : tr("Scrivi un messaggio… (Invio per inviare, Maiusc+Invio per andare a capo)");
}
$("#research-btn").addEventListener("click", () => {
  state.research = !state.research;
  renderResearchBtn();
  if (state.research) toast(tr("Ricerca approfondita: scrivi la domanda e invia (usa internet)"), 3500);
  $("#input").focus();
});
function startResearch(question) {
  const chat = state.chat;
  const model = $("#model-select").value || state.settings.model;
  const m = { role: "assistant", content: "", thinking: "", steps: [], model, time: Date.now(), research: true };
  chat.messages.push(m);
  const index = chat.messages.length - 1;
  const el = messageEl(m, index);
  fillMessage(el, m, true);
  messagesEl.appendChild(el);
  scrollBottom();
  const rid = uid();
  state.streaming = { rid, index, el, chat: state.chat, pending: false };
  setSending(true);
  // un po' di contesto: gli ultimi messaggi, per le domande che dipendono dalla conversazione
  const context = chat.messages.slice(Math.max(0, index - 5), index - 1)
    .map((x) => `${x.role === "user" ? "Utente" : "Assistente"}: ${(x.content || "").replace(/KXTOOL\d+KX/g, "").slice(0, 800)}`).join("\n");
  send("research", { rid, model, question, context });
}
const PHASE = { piano: tr("preparo il piano"), cerco: tr("cerco sul web"), "scarico le pagine": tr("scarico le pagine"), leggo: tr("leggo le fonti"),
  approfondisco: tr("approfondisco i punti mancanti"), "scrivo il rapporto": tr("scrivo il rapporto"), fatto: tr("fatto"), fermata: tr("fermata") };
function researchStepHtml(st) {
  const r = st.research || { phase: "piano", queries: [], sources: [] };
  const running = st.code === undefined;
  const useful = r.sources.filter((x) => x.ok).length;
  const status = st.error ? tr("errore:") + " " + esc(st.error) : running ? (PHASE[r.phase] || r.phase) + "…" : L`${useful} fonti utili su ${r.sources.length} lette`;
  const qs = r.queries.length ? `<div class="rs-q">${r.queries.map((q) => `<span>🔎 ${esc(q)}</span>`).join("")}</div>` : "";
  const src = r.sources.map((x) => `<li class="${x.ok ? "ok" : /niente|non leggibile/.test(x.status) ? "no" : ""}"><a href="${esc(x.url)}" title="${esc(x.url)}">${esc(x.title || x.url)}</a>` +
    `<small>${esc(hostOf(x.url))} · ${esc(x.status)}</small></li>`).join("");
  const now = running && r.note ? `<div class="rs-now muted">${esc(r.note)}</div>` : "";
  return L`<div class="tool-step research"><details${running ? " open" : ""}><summary>🔬 Ricerca approfondita: «${esc(st.code_src)}» <span class="muted">${status}</span></summary>` +
    qs + (src ? `<ol class="rs-src">${src}</ol>` : "") + now + `</details></div>`;
}

let planRoute = null;  // durante un evento di un passo del piano: il "messaggio" di quel passo
const target = (s) => { if (planRoute) return planRoute; const m = s.chat.messages[s.index]; return s.alt ? m.alt : m; };

function startCompare(index) {
  const m = state.chat.messages[index];
  const other = state.models.find((x) => x !== m.model);
  if (!other) return toast(tr("Serve almeno un altro modello installato"));
  m.alt = { content: "", thinking: "", steps: [], model: other };
  const el = messagesEl.querySelector(`.msg[data-index="${index}"]`);
  const rid = uid();
  state.streaming = { rid, index, el, alt: true, chat: state.chat, pending: false };
  fillMessage(el, m, "alt");
  setSending(true);
  const payload = { rid, model: other, messages: apiMessages(index), think: $("#think-toggle").checked };
  const tools = [];
  if ($("#tools-toggle").checked) tools.push("python");
  if ($("#notes-toggle").checked) tools.push("notes");
  if ($("#web-toggle").checked) tools.push("web", "web_fetch");
  payload.tools = tools;
  send("chat", payload);
}

function setSending(on) {
  const b = $("#send");
  b.classList.toggle("stop", on);
  b.innerHTML = on ? ICON.stop : ICON.send;
  b.title = on ? tr("Ferma") : tr("Invia");
}

/* aggiornamenti in streaming, al massimo uno per frame */
function scheduleStreamRender() {
  const s = state.streaming;
  if (!s || s.pending) return;
  s.pending = true;
  requestAnimationFrame(() => {
    if (state.streaming !== s) return;
    const t0 = performance.now();
    if (state.chat !== s.chat) { s.pending = false; return; }   // si sta guardando un'altra chat: si aggiorna solo il testo
    fillMessage(s.el, s.chat.messages[s.index], s.alt ? "alt" : true);
    if (followChat) scrollBottom();
    // ragionamenti lunghi: ridisegnare tutto a ogni frame blocca la finestra; se costa, si aspetta un po' di più
    const cost = performance.now() - t0;
    if (cost > 25) setTimeout(() => { s.pending = false; if (state.streaming === s) scheduleStreamRender(); }, Math.min(1000, cost * 4));
    else s.pending = false;
  });
}

/* ------------------------------------------------------------------ */
/* Eventi dal backend                                                   */
/* ------------------------------------------------------------------ */

window.fromBackend = (msg) => {
  // gli eventi dei passi di un piano arrivano come "rid:wN": vanno nel riquadro di quel passo
  const s0 = state.streaming;
  if (msg.rid && s0 && typeof msg.rid === "string" && msg.rid.startsWith(s0.rid + ":w")) {
    const st = s0.chat.messages[s0.index]?.steps?.findLast?.((x) => x.tool === "plan");
    const item = st?.plan?.[+msg.rid.split(":w")[1]];
    if (!item) return;
    item.sub ||= { content: "", thinking: "", steps: [] };
    planRoute = item.sub;
    try { return handleBackend({ ...msg, rid: s0.rid }); } finally { planRoute = null; }
  }
  return handleBackend(msg);
};
function handleBackend(msg) {
  switch (msg.kind) {
    case "settings_patch":
      Object.assign(state.settings, msg.settings);
      if (msg.settings.notes_folders?.length) wzDone("notes");
      break;
    case "pylibs": {
      const el = $("#s-pylibs");
      el.dataset.missing = (msg.missing || []).join(", ");
      el.innerHTML = msg.error ? esc(tr("L'interprete non parte: ") + msg.error)
        : msg.missing?.length ? L`Mancano: ${esc(msg.missing.join(", "))} <button type="button" data-pylibs>Installa</button>`
        : tr("Librerie per calcoli, dati e documenti: tutte presenti ✓");
      wzDone("pylibs", !msg.error && !msg.missing?.length);
      break;
    }
    case "settings":
      if (msg.settings.ui_lang && msg.settings.ui_lang !== LANG) { setLang(msg.settings.ui_lang); return; }
      state.settings = msg.settings;
      if (msg.defaults) { state.defaults = msg.defaults; state.limits = msg.limits || {}; }
      if (msg.version) { state.version = msg.version; $("#up-version").textContent = L`Questa è la versione ${msg.version}.`; }
      if (!state.updateAsked && !window.STUDIOLO_VSCODE) { state.updateAsked = true; send("update_check"); }
      $("#tools-toggle").checked = msg.settings.tools !== false;
      $("#notes-toggle").checked = msg.settings.notes_tool !== false;
      $("#images-toggle").checked = msg.settings.images_tool !== false;
      $("#web-toggle").checked = !!msg.settings.web_tool;
      $("#ask-toggle").checked = msg.settings.ask_tool !== false;
      $("#plan-toggle").checked = msg.settings.plan_tool !== false;
      $("#agent-toggle").checked = !!msg.settings.agent_tool;
      $("#think-toggle").checked = !!msg.settings.think;
      fillModeSelect();
      setChatZoom(msg.settings.chat_zoom || 1, false, false);
      if (!state.chat) newChat();
      break;
    case "chats":
      state.chats = msg.chats;
      if (msg.groups) state.groups = msg.groups;
      renderChatList();
      maybeWelcome();
      break;
    case "chat": {
      const s = state.streaming;
      if (s && msg.chat.id === s.chat.id) {
        // si torna alla chat che sta rispondendo: quella in memoria (su disco manca la risposta in corso)
        state.chat = s.chat;
        renderChat();
        s.el = messagesEl.querySelector(`.msg[data-index="${s.index}"]`) || s.el;
        fillMessage(s.el, s.chat.messages[s.index], s.alt ? "alt" : true);
        if (followChat) scrollBottom();
      } else {
        state.chat = msg.chat;
        renderChat();
      }
      break;
    }
    case "engine": {
      const el = $("#engine-status");
      el.innerHTML = `<span>${linkify(msg.text || "")}</span>`;
      el.classList.toggle("err", !msg.ok);
      el.classList.toggle("ok", !!msg.ok);
      break;
    }
    case "data_info": state.dataInfo = msg; renderData(); break;
    case "uninstall_info": renderUninstall(msg); break;
    case "update_info": showUpdate(msg); break;
    case "update_progress": updateProgress(msg); break;
    case "uninstall_progress": $("#un-progress").hidden = false; $("#un-progress").textContent = msg.text; break;
    case "uninstall_done":
      $("#un-progress").innerHTML = tr("Fatto. Studiolo si chiude tra poco.") +
        (msg.saved ? "<br>" + L`Le tue chat sono state messe al sicuro in <code>${esc(msg.saved)}</code>.` : "") +
        (msg.program ? "<br>" + tr("Il programma sparisce appena la finestra si chiude.") : "");
      break;
    case "vscode_status": case "vscode_install": case "vscode_uninstall": vscodeStatus(msg); break;
    case "web_quota": state.webQuota = msg; renderWebQuota(); break;
    case "chat_files_left": {
      const n = msg.items.length, mb = (msg.items.reduce((t, i) => t + i.size, 0) / 1e6).toFixed(1);
      const names = msg.items.slice(0, 3).map((i) => i.name).join(", ") + (n > 3 ? "…" : "");
      ask(L`La chat usava ${n} allegati che nessun'altra chat usa (${names}, ${mb} MB). Metterli nel cestino?`,
        { ok: tr("🗑 Anche gli allegati"), cancel: tr("Tienili"), danger: true }).then((y) => {
        if (y) send("data_trash", { paths: msg.items.map((i) => i.path), refresh: !!$("#data-dlg")?.open });
      });
      break;
    }
    case "model_status":
      state.modelStatus = msg;
      if (!msg.loading) state.enginePending = state.modelPending = null;
      renderModelDot(); break;
    case "models": {
      state.models = msg.models;
      const sel = $("#model-select");
      const want = $("#model-select").value || state.chat?.model || state.settings.model;
      // i modelli di embedding servono alla ricerca negli appunti, non per chattare
      state.embedModels = msg.models.filter(isEmbed);
      state.models = msg.models.filter((m) => !isEmbed(m));
      sel.innerHTML = state.models.map((m) => `<option value="${esc(m)}"${m === want ? " selected" : ""}${mname(m) !== m ? ` title="${esc(m)}"` : ""}>${esc(mname(m))}</option>`).join("");
      if (!state.models.length) sel.innerHTML = tr("<option value=''>nessun modello</option>");
      sel.insertAdjacentHTML("beforeend", L`<option value="__models">⚙ Gestisci modelli…</option>`);
      renderWzModel();
      break;
    }
    case "models_info": renderModelsDlg(msg); renderWzModel(); if (msearch.results.length) renderModelResults(); break;
    case "model_search": modelSearchResults(msg); break;
    case "compact_done": compactDone(msg); break;
    case "compact_progress":
      if (state.compacting?.cid === msg.cid) { Object.assign(state.compacting, { step: msg.step, total: msg.total }); placeCompactMark(); }
      break;
    case "model_variants": modelVariants(msg); break;
    case "model_pull": modelPullProgress(msg); break;
    case "engine_job": engineJob(msg); break;
    case "engine_latest": {
      if (msg.error) { toast(tr("Impossibile controllare: ") + msg.error, 5000); break; }
      if (msg.version === msg.current) { toast(L`Il motore è già all'ultima versione (Ollama ${msg.current})`, 4000); break; }
      ask(L`È uscita Ollama ${msg.version} (ora hai ${msg.current || "?"}).\nScaricarla da GitHub (${(msg.size / 1e9).toFixed(1)} GB) e usarla al posto di quella attuale?\nLa versione vecchia resta da parte in ~/.local/share/studiolo/ollama.old.`, { ok: tr("Aggiorna") })
        .then((y) => y && send("engine_update"));
      break;
    }
    case "wait_note": {
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      target(s).waitNote = msg.text;
      scheduleStreamRender();
      break;
    }
    case "delta": {
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      const m = target(s);
      m.content += msg.content || "";
      m.thinking += msg.thinking || "";
      if (m.content.includes("<channel|>")) unleakThought(m);
      if (conv.rid === s.rid && !s.alt) convFeed(m.content, false);
      scheduleStreamRender();
      break;
    }
    case "done": {
      setTimeout(pollModelStatus, 500);   // il modello ora è in memoria
      if ($("#web-toggle").checked && state.webQuota?.engine) setTimeout(() => send("web_quota", { force: true }), 800);
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      hideAsk();
      const m = target(s);
      if (msg.error) m.error = msg.error;
      if (msg.stopped) m.stopped = true;
      if (msg.stats) m.stats = msg.stats;
      delete m.waitNote;
      if (!m.thinking?.trim()) delete m.thinking;
      if (!m.steps?.length) delete m.steps;
      const main = s.chat.messages[s.index];
      // titolo automatico dopo la prima risposta
      if (!s.alt && s.index === 1 && !s.chat.autoTitle && m.content && !msg.error) {
        s.chat.autoTitle = true;
        send("make_title", { id: s.chat.id, model: m.model, user: s.chat.messages[0].content, assistant: m.content });
      }
      state.streaming = null;
      setSending(false);
      if (conv.on && conv.rid === s.rid) {
        conv.rid = null;
        if (msg.error || msg.stopped || !convFeed(m.content, true)) send("conv_listen");
        if (msg.error) toast(tr("Errore: ") + msg.error, 5000);
      }
      if (state.chat !== s.chat) {
        // la risposta è finita mentre si leggeva un'altra chat: si salva e lo si dice, senza toccare quella aperta
        if (msg.stats?.prompt_eval_count) s.chat.ctx_used = msg.stats.prompt_eval_count + (msg.stats.eval_count || 0);
        if (s.chat.messages.length) send("save_chat", { chat: s.chat });
        state.bgChat = s.chat;    // il titolo automatico arriva dopo
        toast(L`Risposta pronta in «${s.chat.title || tr("Chat")}»`, 5000);
        break;
      }
      fillMessage(s.el, main, false);
      if (followChat) scrollBottom();
      // una risposta con un'app HTML la apre subito nel pannello accanto, come gli artifact
      if (!msg.error && !msg.stopped) {
        const blk = [...s.el.querySelectorAll('.bubble .codeblock[data-kind="html"]')].filter((b) => !b.closest(".thinking, .doc-preview")).pop();
        if (blk && $(":scope > pre > code", blk).textContent.length > 400) { openArtifact(blk); watchAutofix(blk); }
      }
      if (msg.stats?.prompt_eval_count) state.chat.ctx_used = msg.stats.prompt_eval_count + (msg.stats.eval_count || 0);
      const pct = updateCtx(true);
      saveChat();
      renderDocPrompts();
      // il compito è finito: se la memoria ha passato la soglia, si compatta adesso (mai a metà di una risposta)
      if (!s.alt && pct >= COMPACT_AT && state.settings.compact_auto !== false) compactChat(false);
      break;
    }
    case "imagegen": {
      const t = $("#images-toggle");
      t.disabled = !msg.ok;
      t.closest("label").classList.toggle("off", !msg.ok);
      if (!msg.ok) t.closest("label").title = tr("Generazione immagini non disponibile: ") + msg.text;
      break;
    }
    case "tool_progress": {
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      const st = target(s).steps.at(-1);
      if (st) { st.progress = [msg.step, msg.total]; scheduleStreamRender(); }
      break;
    }
    case "tool_start": case "tool_out": case "tool_end": {
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      const m = target(s);
      if (msg.kind === "tool_start") {
        const step = { code_src: msg.code, output: "", tool: msg.tool || "python" };
        if (msg.options) { step.options = msg.options; step.multiple = !!msg.multiple; }
        if (msg.plan) step.plan = msg.plan.map((p) => ({ ...p, status: "todo" }));
        for (const k of ["title", "fn", "doc", "lang", "path", "server", "args"]) if (msg[k]) step[k] = msg[k];
        if (msg.plan_kind) step.kind = msg.plan_kind;
        if (msg.fs) Object.assign(step, { fs: msg.fs, preview: msg.preview, approve: msg.approve, new_file: msg.new_file });
        else if (msg.approve) Object.assign(step, { preview: msg.preview, approve: msg.approve });
        m.steps.push(step);
        if (step.tool === "ask") { showAsk(s.rid, step); convAsk(s, step); }
        if (step.approve) showApprove(s.rid, step);
        m.content += `\n\nKXTOOL${m.steps.length - 1}KX\n\n`;
      } else {
        const st = m.steps.at(-1);
        if (!st) return;
        if (msg.kind === "tool_out") st.output += msg.text;
        else {
          st.code = msg.code; st.images = msg.images;
          if (msg.results) st.results = msg.results;
          if (msg.presence?.length) st.presence = msg.presence;
          if (msg.via) st.via = msg.via;
          if (msg.image) st.image = msg.image;
          if (msg.error) st.error = msg.error;
          if (msg.answer !== undefined) { st.answer = msg.answer; hideAsk(); }
          if (st.tool === "python" && msg.code) offerPylibs(st.output);
          if (st.tool === "mcp") {
            if (msg.output !== undefined) st.output = msg.output;
            for (const k of ["denied", "approved"]) if (msg[k] !== undefined) st[k] = msg[k];
            if (st.approve) hideApprove();
          }
          if (st.tool === "fs") {
            if (msg.output !== undefined) st.output = msg.output;
            for (const k of ["denied", "approved", "path", "before", "workdir", "moves"]) if (msg[k] !== undefined) st[k] = msg[k];
            if (st.approve) hideApprove();
          }
          delete st.progress;
        }
      }
      scheduleStreamRender();
      break;
    }
    case "workdir": setWorkdir(msg.path); break;
    case "pdf_study": openPdf(msg); break;
    case "pdf_study_page": pdfPageArrived(msg); break;
    case "pdf_study_text": if (msg.path === pdf.path) { pdf.texts[msg.page] = msg.text; } break;
    case "plan_progress": {
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      const st = target(s).steps.findLast((x) => x.tool === "plan");
      const item = st?.plan?.[msg.index];
      if (item) { Object.assign(item, { status: msg.status, error: msg.error, secs: msg.secs }); scheduleStreamRender(); }
      break;
    }
    case "research_progress": {
      const s = state.streaming;
      if (!s || s.rid !== msg.rid) return;
      const st = target(s).steps.at(-1);
      if (st?.tool === "research") { st.research = msg.state; scheduleStreamRender(); }
      break;
    }
    case "pdf_images": {
      msg.images.forEach((data, i) => state.attachments.push({ name: `${msg.name} p.${i + 1}`, mime: "image/jpeg", data }));
      renderAttachments();
      toast(L`${msg.name}: PDF scansionato, ${msg.images.length} pagine allegate come immagini (il modello le legge)`, 6000);
      break;
    }
    case "data_file": {
      if (msg.need_libs) {
        ask(L`Per leggere ${msg.name} servono le librerie per i dati (pandas, Excel). Le installo? Servono qualche minuto e circa 300 MB.`, { ok: tr("Installa") })
          .then((y) => y && installPylibs());
        break;
      }
      if (msg.error) { toast(`${msg.name}: ${msg.error}`, 6000); break; }
      state.attachments.push({ name: msg.name, mime: "text/plain", text: msg.text, dataPath: msg.path });
      renderAttachments();
      toast(msg.chars !== undefined ? L`${msg.name}: testo estratto, il file resta modificabile` : L`${msg.name}: ${msg.rows} righe × ${msg.cols} colonne`);
      break;
    }
    case "pdf_text": {
      if (msg.error) { toast(`${msg.name}: ${msg.error}`, 5000); break; }
      if (msg.doc && msg.text !== undefined) {
        // sta nel messaggio; se insieme agli altri allegati diventa troppo, all'invio passa alla lettura a parti
        state.attachments.push({ name: msg.name, mime: "text/plain", text: msg.text, doc: msg.doc, file: msg.file });
        renderAttachments();
        toast(L`${msg.name}: testo estratto (~${Math.round(msg.text.length / 3.5)} token)`);
        break;
      }
      if (msg.doc) {
        // troppo grande per stare intero nel messaggio: gemma lo leggerà a parti quando invii
        state.attachments.push({ name: msg.name, mime: "text/plain", doc: msg.doc, file: msg.file });
        renderAttachments();
        toast(L`${msg.name}: ${msg.doc.pages} pagine (~${Math.round(msg.doc.tokens / 1000)}k token), più della memoria del modello: lo leggerà a parti quando invii`, 7000);
        break;
      }
      state.attachments.push({ name: msg.name, mime: "text/plain", text: msg.text });
      renderAttachments();
      const tokens = Math.round(msg.text.length / 3.5);
      const ctx = state.settings.num_ctx || 16384;
      if (tokens > ctx * 0.6) toast(L`${msg.name}: ~${tokens} token, troppo per il contesto (${ctx}). Aumentalo nelle Impostazioni.`, 7000);
      else toast(L`${msg.name}: testo estratto (~${tokens} token)`);
      break;
    }
    case "mcp_test": mcpTestResult(msg); break;
    case "screen_shot": {
      if (msg.error) toast(L`Impossibile catturare lo schermo: ${msg.error}`, 7000);
      else if (msg.data) attachScreenshot(msg.data);
      break;
    }
    case "run_out": {
      const box = document.getElementById("run-" + msg.runid);
      if (!box) return;
      const pre = $("pre", box);
      const span = document.createElement("span");
      if (msg.stream === "err") span.className = "err";
      span.textContent = msg.text;
      pre.appendChild(span);
      pre.scrollTop = pre.scrollHeight;
      break;
    }
    case "run_end": {
      const box = document.getElementById("run-" + msg.runid);
      if (!box) return;
      $(".status", box).textContent = msg.code === 0 ? tr("✓ completato") : `terminato (codice ${msg.code})`;
      $("[data-ract=stop]", box)?.remove();
      $("form.stdin", box)?.remove();
      if (msg.code !== 0) {
        const fix = document.createElement("button");
        fix.dataset.ract = "fix";
        fix.textContent = tr("🔧 Correggi");
        $(".head", box).insertBefore(fix, $("[data-ract=close]", box));
      }
      if ((msg.images || []).some((i) => i.file)) box.insertAdjacentHTML("beforeend", outputFilesHtml(msg.images));
      for (const img of (msg.images || []).filter((i) => i.src)) {
        const i = document.createElement("img");
        i.src = img.src; i.alt = img.name; i.title = img.name;
        box.appendChild(i);
      }
      if (!$("pre", box).textContent && !(msg.images || []).length) $("pre", box).textContent = tr("(nessun output)");
      break;
    }
    case "notes_status":
      $("#notes-status").textContent = tr("Appunti: ") + msg.text;
      $("#notes-reindex").disabled = !!msg.building;
      break;
    case "print_done":
      document.title = "Studiolo";
      break;
    case "dictation": onDictation(msg); break;
    case "memories": state.memories = msg.memories; renderMemories(); break;
    case "title":
      if (state.chat?.id === msg.id) { state.chat.title = msg.title; $("#chat-title").textContent = msg.title; saveChat(); }
      else if (state.bgChat?.id === msg.id) { state.bgChat.title = msg.title; send("save_chat", { chat: state.bgChat }); }
      break;
    case "search_results":
      if (msg.q === $("#chat-search").value.trim()) renderSearchResults(msg.results);
      break;
    case "voices_info": renderVoices(msg); break;
    case "voice_download": voiceDownload(msg); break;
    case "conv": convState(msg); break;
    case "conv_text": convText(msg); break;
    case "conv_said": convSaid(); break;
    case "conv_barge": convBarge(); break;
    case "speak_end":
      if (speaking) { const old = speaking; speaking = null; refreshMeta(old); }
      if (msg.error) toast(msg.error);
      break;
    case "toast": toast(msg.text, msg.ms); break;
    case "error": toast(tr("Errore: ") + msg.text, 5000); break;
  }
};

/* ------------------------------------------------------------------ */
/* Azioni utente                                                        */
/* ------------------------------------------------------------------ */

function copyText(text) {
  const done = () => toast(tr("Copiato"));
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(done, () => fallbackCopy(text, done));
  } else fallbackCopy(text, done);
}
function fallbackCopy(text, done) {
  const t = document.createElement("textarea");
  t.value = text; document.body.appendChild(t); t.select();
  document.execCommand("copy"); t.remove(); done();
}

const EXT = { python: "py", py: "py", bash: "sh", sh: "sh", shell: "sh", javascript: "js", js: "js", html: "html",
  svg: "svg", mermaid: "mmd", json: "json", c: "c", cpp: "cpp", rust: "rs", latex: "tex", tex: "tex", markdown: "md",
  md: "md", matlab: "m", octave: "m", julia: "jl", r: "R", fortran: "f90", java: "java", go: "go", typescript: "ts",
  ts: "ts", lua: "lua", ruby: "rb", sql: "sql", yaml: "yaml", css: "css", haskell: "hs", scala: "scala", kotlin: "kt",
  "c++": "cpp", cc: "cpp", cxx: "cpp", csharp: "cs", swift: "swift", php: "php", verilog: "v", vhdl: "vhd" };

messagesEl.addEventListener("click", (ev) => {
  const btn = ev.target.closest("button");
  if (!btn) return;
  if (btn.classList.contains("sugg")) { const i = $("#input"); i.value = btn.dataset.text; i.focus(); i.dispatchEvent(new Event("input")); return; }
  if (btn.dataset.img === "save") { send("save_image", { path: btn.dataset.path }); return; }
  if (btn.dataset.fsundo !== undefined) { fsUndo(btn); return; }
  if (btn.dataset.pdfgo) {
    if (pdf.path === btn.dataset.path) setPdfPage(+btn.dataset.pdfgo);
    else if (btn.dataset.path) { pdf.goto = +btn.dataset.pdfgo; send("pdf_study_load", { path: btn.dataset.path }); }
    return;
  }
  // pulsanti dei blocchi di codice
  const block = btn.closest(".codeblock");
  if (block && btn.dataset.ver === "reset") { resetBlock(block); return; }
  if (block && btn.dataset.ver) { setVersion(block, btn.dataset.ver); return; }
  if (block && btn.dataset.act) {
    const code = $(":scope > pre > code", block).textContent;
    const lang = block.dataset.lang;
    switch (btn.dataset.act) {
      case "copy": copyText(code); break;
      case "save": send("save_file", { name: `codice.${EXT[lang] || "txt"}`, data: code }); break;
      case "toggle": block.classList.toggle("collapsed"); break;
      case "preview": {
        let prev = $(".preview", block);
        if (prev) { prev.remove(); break; }
        prev = document.createElement("div");
        prev.className = "preview";
        if (DOC_LANGS.has(lang)) {
          prev.classList.add("doc-preview");
          prev.innerHTML = lang === "latex" || lang === "tex" ? latexToHtml(code) : renderMarkdown(code);
          $(":scope > pre", block).after(prev);  // sotto al codice: anche nella vista affiancata
          break;
        }
        const f = document.createElement("iframe");
        f.sandbox = "allow-scripts"; // isolato: niente accesso all'app
        f.srcdoc = code;
        prev.appendChild(f);
        block.insertBefore(prev, $(":scope > pre", block));
        break;
      }
      case "run": runBlock(block, lang, code); break;
      case "panel": openArtifact(block); break;
      case "edit": toggleEdit(block, btn); break;
    }
    return;
  }
  // pulsanti sotto i messaggi
  const msgEl = btn.closest(".msg");
  if (!msgEl || !btn.dataset.mact || !state.chat) return;
  const i = +msgEl.dataset.index;
  const m = state.chat.messages[i];
  switch (btn.dataset.mact) {
    case "copy": copyText(m.role === "assistant" ? expandSteps(m) : m.content); break;
    case "delete":
      if (state.streaming) return;
      state.chat.messages.splice(i, 1);
      if (state.chat.compact && i < state.chat.compact.upto) state.chat.compact.upto--;
      if (state.chat.compact?.head && i < state.chat.compact.head) state.chat.compact.head--;
      saveChat(); renderChat(); break;
    case "speak": speak(m, msgEl); break;
    case "compare":
      if (state.streaming) return;
      startCompare(i); break;
    case "drop-alt": delete m.alt; fillMessage(msgEl, m, false); saveChat(); break;
    case "use-alt": {
      const a = m.alt;
      delete m.alt;
      Object.assign(m, { content: a.content, thinking: a.thinking, steps: a.steps, model: a.model, stats: a.stats, error: a.error });
      fillMessage(msgEl, m, false); saveChat(); break;
    }
    case "regen":
      if (state.streaming) return;
      state.chat.messages.splice(i);
      renderChat(); startAssistant(); break;
    case "edit":
      if (state.streaming) return;
      $("#input").value = m.content.replace(DOC_LINE_RE, "");
      state.attachments = [...(m.attachments || []), ...(m.docs || []).map((d) => ({ name: d.name, mime: "text/plain", doc: d }))];
      state.chat.messages.splice(i);
      renderAttachments(); renderChat(); autoGrow(); saveChat();
      $("#input").focus(); break;
  }
});

/* ---------- modifica del codice direttamente nel riquadro ---------- */
const FENCE_RE = /(^|\n)([ \t]*)(`{3,}|~{3,})([^\n]*)\n([\s\S]*?)\n\2\3[ \t]*(?=\n|$)/g;
function docPreview(block, text) {
  const prev = $(".doc-preview", block), lang = block.dataset.lang;
  if (prev) prev.innerHTML = lang === "latex" || lang === "tex" ? latexToHtml(text) : renderMarkdown(text);
}
function toggleEdit(block, btn) {
  /* Mentre scrivi, il codice resta colorato: sopra al codice evidenziato c'è una casella di testo
     trasparente (si vede solo il cursore) e a ogni tasto il colore viene ricalcolato. */
  const code = $(":scope > pre > code", block), pre = $(":scope > pre", block), lang = block.dataset.lang;
  let ta = $("textarea.code-edit", block);
  if (ta) {
    const text = ta.value.replace(/\n$/, "");
    ta.remove();
    block.classList.remove("editing");
    btn.textContent = tr("✎ Modifica");
    if (block.dataset.orig) block._mod = text;
    code.innerHTML = hl(text, lang);
    docPreview(block, text);
    artifactSync(block, text);
    saveBlock(block, text);
    return;
  }
  // si modifica sempre la versione modificata (l'originale resta com'è)
  if (block.dataset.ver && block.dataset.ver !== "mod") setVersion(block, "mod");
  block.classList.remove("collapsed");
  block.classList.add("editing");
  btn.textContent = tr("✓ Fatto");
  ta = document.createElement("textarea");
  ta.className = "code-edit";
  ta.spellcheck = false;
  ta.autocapitalize = "off";
  ta.value = code.textContent;
  pre.appendChild(ta);
  const fit = () => {
    ta.style.height = "0px";
    ta.style.width = "0px";
    ta.style.height = Math.max(pre.scrollHeight, ta.scrollHeight) + "px";
    ta.style.width = Math.max(pre.scrollWidth, ta.scrollWidth) + "px";
  };
  ta.addEventListener("input", () => {
    // riga vuota finale: senza, l'ultima riga nuova non avrebbe altezza nel codice evidenziato
    code.innerHTML = hl(ta.value, lang) + (ta.value.endsWith("\n") ? " " : "");
    fit();
    // anteprima Markdown/LaTeX aperta: si aggiorna mentre scrivi
    clearTimeout(block._prevT);
    block._prevT = setTimeout(() => docPreview(block, ta.value), 250);
  });
  fit();
  ta.focus({ preventScroll: true });
  ta.setSelectionRange(0, 0);
}
function saveBlock(block, text) {
  const msgEl = block.closest(".msg");
  if (!msgEl || !state.chat || block.closest(".thinking, .compare, .doc-preview")) return;
  const m = state.chat.messages[+msgEl.dataset.index];
  if (!m) return;
  const blocks = [...msgEl.querySelectorAll(".bubble .codeblock")].filter((b) => !b.closest(".thinking, .doc-preview"));
  const n = blocks.indexOf(block);
  if ((m.content.match(FENCE_RE) || []).length !== blocks.length) {
    toast(tr("Modifica attiva solo per ora: questo blocco non si può salvare nella chat"));
    return;
  }
  let k = -1, changed = false;
  m.content = m.content.replace(FENCE_RE, (all, pre, ind, fence, info, body) => {
    if (++k !== n) return all;
    const ded = body.split("\n").map((l) => l.startsWith(ind) ? l.slice(ind.length) : l).join("\n");
    changed = ded !== text;
    // la prima volta che il blocco viene modificato si tiene la versione originale
    if (changed) { m.codeOrig ??= {}; m.codeOrig[n] ??= ded; }
    const indented = text.split("\n").map((l) => (l ? ind + l : l)).join("\n");
    return `${pre}${ind}${fence}${info}\n${indented}\n${ind}${fence}`;
  });
  if (changed) {
    m.edited = true; saveChat();
    toast(tr("Codice modificato e salvato. L'originale resta: scegli la vista nella barra del riquadro"));
    decorateVersions($(".bubble", msgEl), m);
  }
}

/* Blocchi modificati: pulsanti per vedere la versione modificata, l'originale o le due affiancate */
const hl = (text, lang) => hljs.getLanguage(lang) ? hljs.highlight(text, { language: lang, ignoreIllegals: true }).value : esc(text);
function markLines(html, text, other) {
  // evidenzia le righe che non compaiono nell'altra versione
  const others = new Set(other.split("\n").map((l) => l.trim()));
  const lines = html.split("\n");
  return text.split("\n").map((l, i) => others.has(l.trim()) ? lines[i] ?? "" : `<span class="diff-line">${lines[i] ?? ""}</span>`).join("\n");
}
function decorateVersions(bubble, m) {
  if (!m.codeOrig || !bubble) return;
  const blocks = [...bubble.querySelectorAll(".codeblock")].filter((b) => !b.closest(".thinking, .compare, .doc-preview"));
  blocks.forEach((block, n) => {
    const orig = m.codeOrig[n];
    if (orig === undefined) return;
    block.dataset.orig = "1";
    block._orig = orig;
    block._mod ??= $(":scope > pre > code", block).textContent;
    $(".ver", block)?.remove();
    const seg = document.createElement("span");
    seg.className = "ver";
    seg.innerHTML = L`<button data-ver="mod" class="on">Modificata</button><button data-ver="orig">Originale</button><button data-ver="side">Affiancate</button>` +
      L`<button data-ver="reset" class="reset" title="Elimina la versione modificata e torna a quella originale">↺ Ripristina</button>`;
    $(".bar .lang", block).after(seg);
    setVersion(block, "mod");
  });
}
async function resetBlock(block) {
  const msgEl = block.closest(".msg");
  const m = msgEl && state.chat?.messages[+msgEl.dataset.index];
  if (!m?.codeOrig || !(await ask(tr("Eliminare la versione modificata e tornare al codice originale?"), { ok: tr("Ripristina"), danger: true }))) return;
  if ($("textarea.code-edit", block)) $("[data-act=edit]", block).click();
  const blocks = [...$(".bubble", msgEl).querySelectorAll(".codeblock")].filter((b) => !b.closest(".thinking, .compare, .doc-preview"));
  const n = blocks.indexOf(block), orig = m.codeOrig[n];
  if (orig === undefined) return;
  let k = -1;
  m.content = m.content.replace(FENCE_RE, (all, pre, ind, fence, info) => {
    if (++k !== n) return all;
    return `${pre}${ind}${fence}${info}\n${orig.split("\n").map((l) => (l ? ind + l : l)).join("\n")}\n${ind}${fence}`;
  });
  delete m.codeOrig[n];
  if (!Object.keys(m.codeOrig).length) delete m.codeOrig;
  saveChat();
  fillMessage(msgEl, m, false);
  toast(tr("Tornato al codice originale"));
}
function setVersion(block, ver) {
  const lang = block.dataset.lang, code = $(":scope > pre > code", block);
  if ($("textarea.code-edit", block)) $("[data-act=edit]", block).click();  // chiude una modifica in corso
  const mod = block._mod, orig = block._orig;
  $(".orig-pane", block)?.remove();
  delete $(":scope > pre", block).dataset.title;
  block.classList.toggle("side", ver === "side");
  for (const b of block.querySelectorAll(".ver button:not(.reset)")) b.classList.toggle("on", b.dataset.ver === ver);
  block.dataset.ver = ver;
  docPreview(block, ver === "orig" ? orig : mod);
  if (ver === "orig") { code.innerHTML = hl(orig, lang); return; }
  code.innerHTML = ver === "side" ? markLines(hl(mod, lang), mod, orig) : hl(mod, lang);
  if (ver === "side") {
    const pane = document.createElement("div");
    pane.className = "orig-pane";
    pane.innerHTML = L`<div class="pane-title">Originale</div><pre><code class="hljs">${markLines(hl(orig, lang), orig, mod)}</code></pre>`;
    $(":scope > pre", block).before(pane);
    $(":scope > pre", block).dataset.title = tr("Modificata");
  }
}
messagesEl.addEventListener("keydown", (e) => {
  const ta = e.target.closest?.("textarea.code-edit");
  if (!ta) return;
  e.stopPropagation();
  const block = ta.closest(".codeblock");
  if (e.key === "Tab") {
    e.preventDefault();
    ta.setRangeText("    ", ta.selectionStart, ta.selectionEnd, "end");
    ta.dispatchEvent(new Event("input"));
  } else if (e.key === "Escape") { e.preventDefault(); $("[data-act=edit]", block).click(); }
  else if (e.key === "Enter" && e.ctrlKey) {
    e.preventDefault();
    $("[data-act=edit]", block).click();
    $("[data-act=run]", block)?.click();
  } else if (e.key === "Enter") {
    // a capo mantenendo il rientro della riga corrente
    e.preventDefault();
    const start = ta.value.lastIndexOf("\n", ta.selectionStart - 1) + 1;
    const indent = ta.value.slice(start).match(/^[ \t]*/)[0];
    ta.setRangeText("\n" + indent, ta.selectionStart, ta.selectionEnd, "end");
    ta.dispatchEvent(new Event("input"));
  }
});

function runBlock(block, lang, code) {
  let box = block.querySelector(":scope > .run-out");
  if (box) box.remove();
  const runid = uid();
  box = document.createElement("div");
  box.className = "run-out";
  box.id = "run-" + runid;
  box.innerHTML = L`<div class="head"><span class="status">in esecuzione…</span><button data-ract="stop">■ Ferma</button><button data-ract="close">✕</button></div><pre></pre>` +
    L`<form class="stdin"><span class="prompt">⌨</span><input placeholder="Input per il programma: scrivi e premi Invio" autocomplete="off" spellcheck="false">` +
    L`<button type="button" data-ract="eof" title="Chiude l'input (come Ctrl+D): per i programmi che leggono fino alla fine">Fine input</button></form>`;
  const form = $("form.stdin", box), inp = $("input", form);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = inp.value + "\n";
    send("run_stdin", { runid, text });
    const span = document.createElement("span");
    span.className = "in";
    span.textContent = text;
    $("pre", box).appendChild(span);
    inp.value = "";
  });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "d" && e.ctrlKey) { e.preventDefault(); send("run_stdin", { runid, eof: true }); form.remove(); }
    e.stopPropagation();
  });
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    e.stopPropagation();
    if (b.dataset.ract === "stop") send("run_stop", { runid });
    if (b.dataset.ract === "eof") { send("run_stdin", { runid, eof: true }); form.remove(); }
    if (b.dataset.ract === "close") { send("run_stop", { runid }); box.remove(); }
    if (b.dataset.ract === "fix") {
      if (state.streaming) return toast(tr("Aspetta la fine della risposta"));
      let out = $("pre", box).textContent;
      if (out.length > 4000) out = out.slice(0, 1000) + "\n...\n" + out.slice(-2800);
      sendMessage(L`Questo codice ha dato un errore. Trova la causa, spiegala in breve e dammi il codice corretto completo.\n\n\`\`\`${lang}\n${code}\n\`\`\`\n\nOutput:\n\`\`\`\n${out}\n\`\`\``);
    }
  });
  block.appendChild(box);
  setTimeout(() => inp.focus({ preventScroll: true }), 50);
  send("run", { runid, lang, code });
}

/* lista chat */
/* ---------- lista chat, con categorie ---------- */
state.groups = [];
function saveGroups() { send("groups_save", { groups: state.groups }); }
function moveChat(id, group) {
  if (state.chat?.id === id) state.chat.group = group;
  send("chat_group", { id, group });
}
async function newGroup(thenMove) {
  const name = await ask(tr("Nome della nuova categoria:"), { ok: tr("Crea"), input: "" });
  if (!name) return;
  const g = { id: uid(), name, collapsed: false };
  state.groups.push(g);
  saveGroups();
  if (thenMove) moveChat(thenMove, g.id);
}
function chatItem(c) {
  const it = document.createElement("div");
  it.className = "chat-item" + (state.chat?.id === c.id ? " active" : "");
  it.draggable = true;
  it.innerHTML = `<span title="${esc(c.title)}">${esc(c.title || tr("Chat"))}</span>` +
    L`<button data-ci="move" title="Sposta in una categoria">📁</button><button data-ci="del" title="Sposta nel cestino">🗑</button>`;
  it.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/chat-id", c.id); e.dataTransfer.effectAllowed = "move"; });
  it.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b?.dataset.ci === "del") {
      ask(L`Spostare "${c.title || tr("Chat")}" nel cestino?`, { ok: tr("🗑 Elimina"), danger: true }).then((y) => {
        if (!y) return;
        if (state.streaming?.chat.id === c.id) return toast(tr("Questa chat sta rispondendo: fermala prima di eliminarla"));
        send("delete_chat", { id: c.id });
        if (state.chat?.id === c.id) newChat();
      });
      return;
    }
    if (b?.dataset.ci === "move") return groupMenu(b, c);
    send("load_chat", { id: c.id });
  });
  return it;
}
function groupMenu(anchor, c) {
  document.querySelector(".group-menu")?.remove();
  const menu = document.createElement("div");
  menu.className = "group-menu";
  const items = [["", tr("Nessuna categoria")], ...state.groups.map((g) => [g.id, g.name])];
  menu.innerHTML = items.map(([id, name]) =>
    `<button data-g="${esc(id)}" class="${(c.group || "") === id ? "on" : ""}">${id ? "📁 " : ""}${esc(name)}</button>`).join("") +
    L`<button data-g="__new">＋ Nuova categoria…</button>`;
  const r = anchor.getBoundingClientRect();
  menu.style.left = Math.min(r.left, innerWidth - 230) + "px";
  menu.style.top = Math.min(r.bottom + 4, innerHeight - 40 - 34 * (items.length + 1)) + "px";
  document.body.appendChild(menu);
  menu.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    menu.remove();
    if (b.dataset.g === "__new") newGroup(c.id);
    else moveChat(c.id, b.dataset.g);
  });
  setTimeout(() => document.addEventListener("click", function close(e) {
    if (!menu.contains(e.target)) { menu.remove(); document.removeEventListener("click", close); }
  }), 0);
}
function dropTarget(el, group) {
  el.addEventListener("dragover", (e) => { if (e.dataTransfer.types.includes("text/chat-id")) { e.preventDefault(); el.classList.add("drop"); } });
  el.addEventListener("dragleave", () => el.classList.remove("drop"));
  el.addEventListener("drop", (e) => {
    e.preventDefault(); el.classList.remove("drop");
    const id = e.dataTransfer.getData("text/chat-id");
    if (id) moveChat(id, group);
  });
}
function renderChatList() {
  const q = $("#chat-search").value.trim().toLowerCase();
  const list = $("#chat-list");
  list.innerHTML = "";
  const visible = state.chats.filter((c) => !q || c.title.toLowerCase().includes(q));
  const ids = new Set(state.groups.map((g) => g.id));
  for (const g of state.groups) {
    const chats = visible.filter((c) => c.group === g.id);
    if (q && !chats.length) continue;
    const sec = document.createElement("div");
    sec.className = "group" + (g.collapsed && !q ? " collapsed" : "");
    sec.innerHTML = `<div class="group-head"><span class="chev">▾</span><span class="gname" title="${esc(g.name)}">${esc(g.name)}</span>` +
      `<span class="count">${chats.length}</span>` +
      L`<button data-ga="new" title="Nuova chat in questa categoria">＋</button><button data-ga="ren" title="Rinomina">✎</button>` +
      L`<button data-ga="del" title="Elimina la categoria (le chat restano)">🗑</button></div><div class="group-body"></div>`;
    const head = $(".group-head", sec), body = $(".group-body", sec);
    chats.forEach((c) => body.appendChild(chatItem(c)));
    if (!chats.length) body.innerHTML = L`<div class="group-empty muted">Trascina qui le chat</div>`;
    head.addEventListener("click", (e) => {
      const a = e.target.closest("button")?.dataset.ga;
      if (a === "new") { newChat(); state.chat.group = g.id; toast(L`Nuova chat in «${g.name}»`); return; }
      if (a === "ren") {
        ask(tr("Nuovo nome della categoria:"), { ok: tr("Rinomina"), input: g.name }).then((n) => { if (n) { g.name = n; saveGroups(); } });
        return;
      }
      if (a === "del") {
        ask(L`Eliminare la categoria «${g.name}»? Le sue ${chats.length} chat restano, senza categoria.`, { ok: tr("Elimina"), danger: true }).then((y) => {
          if (y) { state.groups = state.groups.filter((x) => x !== g); saveGroups(); }
        });
        return;
      }
      g.collapsed = !g.collapsed; saveGroups(); sec.classList.toggle("collapsed", g.collapsed);
    });
    dropTarget(sec, g.id);
    list.appendChild(sec);
  }
  const loose = visible.filter((c) => !c.group || !ids.has(c.group));
  const sec = document.createElement("div");
  sec.className = "group loose";
  if (state.groups.length) sec.innerHTML = L`<div class="group-head plain"><span class="gname">Chat</span></div>`;
  loose.forEach((c) => sec.appendChild(chatItem(c)));
  dropTarget(sec, "");
  list.appendChild(sec);
  if (!q) {
    const add = document.createElement("button");
    add.className = "new-group";
    add.textContent = tr("＋ Nuova categoria");
    add.onclick = () => newGroup();
    list.insertBefore(add, list.firstChild);
  }
}

/* allegati */
const DOC_LINE_RE = /\n\n📄 \*\*[^\n]*\*\* — (?:documento grande \(\d+ pagine\): letto a parti|large document \(\d+ pages\): read in parts)/g;
// Domande di esempio per i documenti: precise, documento per documento, con la prova (frase e pagina).
// Sono quelle che danno risposte affidabili: gli errori stanno quasi sempre nelle generalizzazioni tra più documenti.
const DOC_PROMPTS = {
  one: [
    [tr("Riassunto con le pagine"), tr("Riassumi il documento: obiettivo, metodo, risultati con i numeri e limiti. Indica la pagina di ogni punto.")],
    [tr("Risultati principali"), tr("Quali sono i 5 risultati principali? Per ognuno cita la frase esatta e la pagina.")],
    [tr("Limiti dichiarati"), tr("Quali limiti dichiarano gli autori? Cita le frasi con la pagina e non aggiungere limiti tuoi.")],
  ],
  many: [
    [tr("Confronto documento per documento"), tr("Per ogni documento: metodo, dati e risultato principale con i numeri e la pagina. Poi una tabella di confronto.")],
    [tr("Accordi e disaccordi con le prove"), tr("Su cosa concordano e su cosa divergono? Per ogni punto cita la frase esatta di ciascun documento con la pagina; se un documento non ne parla, scrivilo.")],
    [tr("Lo stesso aspetto in ogni documento"), tr("Come affronta ciascun documento [l'aspetto che ti interessa]? Rispondi documento per documento con le pagine, senza generalizzare.")],
  ],
  after: [
    [tr("✓ Verifica la risposta"), tr("Controlla la tua ultima risposta: per ogni frase che parla di più documenti (entrambi, tutti, nessuno, a differenza di) cita il passaggio esatto di ciascuno con la pagina. Correggi o togli quello che non trovi.")],
    [tr("Dove lo dice?"), tr("Dove lo dice esattamente? Citami la frase del documento con la pagina.")],
  ],
};

function renderDocPrompts() {
  let box = $("#doc-prompts");
  if (!box) {
    box = document.createElement("div");
    box.id = "doc-prompts";
    $("#attachments").after(box);
  }
  const n = state.attachments.filter((a) => a.doc || /\.pdf$/i.test(a.name || "")).length;
  const chatDocs = state.chat?.messages?.some((m) => m.docs?.length);
  const last = state.chat?.messages?.at(-1);
  const list = n ? DOC_PROMPTS[n > 1 ? "many" : "one"]
    : (chatDocs && last?.role === "assistant" && !state.streaming && !$("#input").value.trim() ? DOC_PROMPTS.after : []);
  box.innerHTML = list.map(([t, p]) => `<button type="button" class="doc-p" title="${esc(p)}" data-p="${esc(p)}">${esc(t)}</button>`).join("");
  box.hidden = !list.length;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest(".doc-p");
  if (!b) return;
  const i = $("#input");
  i.value = b.dataset.p;
  i.focus();
  const k = i.value.indexOf("[");        // il segnaposto tra parentesi quadre resta selezionato, pronto da sostituire
  if (k >= 0) i.setSelectionRange(k, i.value.indexOf("]", k) + 1);
  i.dispatchEvent(new Event("input"));
});

/* ---------- 💡 suggerimenti mentre scrivi: dal testo e da cosa c'è già, l'app propone cosa attivare o allegare.
   Solo proposte: un clic fa l'azione, nulla si accende da solo. Regole semplici (italiano e inglese), niente modello. */
const HINTS = [
  // [id, icona e testo, la richiesta ne ha bisogno?, è già a posto?, azione]
  ["data", "📊 Allega il file di dati",
    (t) => /\b(csv|excel|xlsx|ods|dataset|spreadsheet|foglio di calcolo)\b/.test(t) && /(analizz|analy[sz]|grafic|plot|chart|statistic|andament|trend|media\b|average|anomal|outlier|confront|compare)/.test(t) && !/\b(crea|creami|fammi|prepara|preparami|genera|make|create|build)\b.{0,25}\b(excel|foglio|xlsx|spreadsheet|sheet)\b/.test(t),
    () => state.attachments.some((a) => a.dataPath || DATA_EXT.test(a.name || "")), () => $("#file-input").click()],
  ["translate", "📎 Allega il documento da tradurre",
    (t) => /(tradu|translat)/.test(t) && /(document|file|pdf|word|docx|pptx|powerpoint|presentazion|presentation|allegat|attach|paper|articol)/.test(t),
    () => state.attachments.some((a) => a.file || a.dataPath || a.doc), () => $("#file-input").click()],
  ["python", "🐍 Accendi Python (calcoli esatti e file Office)",
    (t) => /(calcol|quanto fa|quanto vale|integra|deriv|equazion|risolvi|matric|autovalor|probabilit|statistic|simula|comput|calculat|solve|equation|eigen|integral|\b(word|excel|powerpoint|docx|xlsx|pptx)\b|tradu|translat|analizz|analy[sz])/.test(t),
    () => $("#tools-toggle").checked, () => toggleOn("#tools-toggle")],
  ["web", "🌐 Accendi Internet (informazioni recenti)",
    (t) => /(\boggi\b|\bieri\b|attualmente|ultim[aei] (notizi|versione|uscit)|notizi|quanto costa|prezz[oi]|meteo|in questo momento|\btoday\b|\blatest\b|\bnews\b|\bprice\b|weather|right now|\b20(2[6-9]|3\d)\b|cerca (su|in) (internet|web|google)|search the web)/.test(t),
    () => $("#web-toggle").checked, () => toggleOn("#web-toggle")],
  ["screen", "🖥 Mostra lo schermo",
    (t) => /(sullo schermo|schermata|questa finestra|che vedo|cosa vedi|on (my|the) screen|screenshot|this window|what i see)/.test(t),
    () => state.attachments.some((a) => a.mime?.startsWith("image/")), () => $("#screen-btn").click()],
  ["agent", "🤖 Lavora su una cartella",
    (t) => /(cartella|folder|\brepo(sitory)?\b|codebase|rinomin|riordin|\bi miei file\b|my files|rename|organi[sz]e (my|the) (files|papers))/.test(t),
    () => agentOn(), () => toggleOn("#agent-toggle")],
  ["notes", "📚 Cerca nei tuoi appunti",
    (t) => /(appunti|miei note|my notes|i miei documenti|my documents)/.test(t),
    () => $("#notes-toggle").checked && (state.settings.notes_folders || []).length,
    () => { toggleOn("#notes-toggle"); if (!(state.settings.notes_folders || []).length) send("notes_add_folder"); }],
  ["images", "🎨 Accendi le immagini",
    (t) => /(disegna|disegnami|illustrazion|genera (un'?|una )?immagin|crea (un'?|una )?immagin|\bdraw\b|generate an image|create an image|\billustration\b)/.test(t),
    () => $("#images-toggle").checked && !$("#images-toggle").disabled,
    () => ($("#images-toggle").disabled ? $("#images-toggle").closest("label").click() : toggleOn("#images-toggle"))],
  ["research", "🔬 Ricerca approfondita con fonti",
    (t) => /(ricerca approfondita|stato dell'arte|rassegna|letteratura su|rapporto con (le )?fonti|literature review|state of the art|in-depth research|report with sources)/.test(t),
    () => !!state.research, () => $("#research-btn").click()],
];
const hintsOff = new Set();          // "idchat:idsuggerimento" nascosti con ✕
function toggleOn(sel) {
  const t = $(sel);
  if (t.checked) return;
  t.checked = true;
  t.dispatchEvent(new Event("change"));
}
function hintsFor(text) {
  const t = (text || "").toLowerCase();
  if (t.trim().length < 8) return [];
  const cid = state.chat?.id || "";
  return HINTS.filter(([id, , need, done]) => !hintsOff.has(cid + ":" + id) && need(t) && !done()).slice(0, 3);
}
function renderHints() {
  let box = $("#hint-chips");
  if (!box) {
    box = document.createElement("div");
    box.id = "hint-chips";
    $("#attachments").before(box);
  }
  const list = state.streaming ? [] : hintsFor($("#input").value);
  box.innerHTML = list.map(([id, label]) => `<span class="hint"><button type="button" class="doc-p" data-hint="${id}">${esc(tr(label))}</button>` +
    `<button type="button" class="hint-x" data-hintx="${id}" title="${esc(tr("Non suggerirlo in questa chat"))}">✕</button></span>`).join("");
  box.hidden = !list.length;
}
let hintTimer = 0;
$("#input").addEventListener("input", () => { clearTimeout(hintTimer); hintTimer = setTimeout(renderHints, 350); });
document.addEventListener("click", (e) => {
  const x = e.target.closest("[data-hintx]");
  if (x) { hintsOff.add((state.chat?.id || "") + ":" + x.dataset.hintx); renderHints(); return; }
  const b = e.target.closest("[data-hint]");
  if (!b) return;
  HINTS.find(([id]) => id === b.dataset.hint)?.[4]();
  setTimeout(renderHints, 50);
  $("#input").focus();
});
["#tools-toggle", "#web-toggle", "#notes-toggle", "#images-toggle", "#agent-toggle"].forEach((s) => $(s).addEventListener("change", () => setTimeout(renderHints, 50)));

function renderAttachments() {
  renderDocPrompts();
  renderHints();
  const box = $("#attachments");
  box.innerHTML = "";
  state.attachments.forEach((a, i) => {
    const chip = document.createElement("div");
    chip.className = "chip";
    chip.innerHTML = (a.mime?.startsWith("image/") ? `<img src="data:${a.mime};base64,${a.data}">` : "📄 ") +
      `<span>${esc(a.name)}</span>` + (a.doc && a.text === undefined ? L`<small class="muted" title="Più grande della memoria del modello: verrà letto a parti">${a.doc.pages} pag. · a parti</small>` : "") +
      L`<button title="Rimuovi">✕</button>`;
    $("button", chip).onclick = () => { state.attachments.splice(i, 1); renderAttachments(); };
    box.appendChild(chip);
  });
}

// file di dati: restano su disco (gemma li apre con pandas), nel messaggio vanno com'è fatto il file e le prime righe
const DATA_EXT = /\.(csv|tsv|xlsx|xlsm|xls|ods|json|docx|pptx)$/i;
function addFiles(files) {
  for (const f of files) {
    const r = new FileReader();
    if (f.type === "application/pdf" || /\.pdf$/i.test(f.name)) {
      if (f.size > 60_000_000) { toast(L`${f.name}: PDF troppo grande`); continue; }
      r.onload = () => { send("pdf_text", { name: f.name, data: r.result.split(",")[1] }); toast(L`Leggo ${f.name}…`); };
      r.readAsDataURL(f);
    } else if (DATA_EXT.test(f.name)) {
      if (f.size > 200_000_000) { toast(L`${f.name}: file troppo grande`); continue; }
      r.onload = () => { send("data_file", { name: f.name, data: r.result.split(",")[1] }); toast(L`Leggo ${f.name}…`); };
      r.readAsDataURL(f);
    } else if (f.type.startsWith("image/")) {
      r.onload = () => {
        state.attachments.push({ name: f.name, mime: f.type, data: r.result.split(",")[1] });
        renderAttachments();
      };
      r.readAsDataURL(f);
    } else {
      if (f.size > 2_000_000) { toast(L`${f.name}: troppo grande (max 2 MB di testo)`); continue; }
      r.onload = () => {
        // un testo più grande della memoria di gemma diventa un documento letto a parti
        if (r.result.length / 3.5 > (Number(state.settings.num_ctx) || 16384) * 0.45) send("doc_store", { name: f.name, text: r.result });
        else { state.attachments.push({ name: f.name, mime: "text/plain", text: r.result }); renderAttachments(); }
      };
      r.readAsText(f);
    }
  }
}

/* composer */
function autoGrow() {
  const t = $("#input");
  t.style.height = "auto";
  t.style.height = Math.min(t.scrollHeight, innerHeight * 0.4) + "px";
}

$("#input").addEventListener("input", autoGrow);
$("#input").addEventListener("input", () => { if (!state.attachments.length) renderDocPrompts(); });
$("#input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendMessage(); }
});
$("#input").addEventListener("paste", (e) => {
  const files = [...(e.clipboardData?.files || [])];
  if (files.length) { e.preventDefault(); addFiles(files); }
});
$("#send").addEventListener("click", () => {
  if (state.streaming) send("stop", { rid: state.streaming.rid });
  else sendMessage();
});
$("#attach").addEventListener("click", () => $("#file-input").click());
// 🖥 leggere lo schermo: la cattura torna come immagine allegata, ridotta a 1920 px (gemma non vede di più)
$("#screen-btn").addEventListener("click", () => { send("screen_capture"); toast(tr("Scegli cosa catturare…")); });
function attachScreenshot(b64) {
  const img = new Image();
  img.onload = () => {
    const k = Math.min(1, 1920 / Math.max(img.width, img.height));
    const c = document.createElement("canvas");
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    const t = new Date();
    state.attachments.push({ name: L`schermo ${t.toLocaleTimeString().slice(0, 5)}.jpg`, mime: "image/jpeg", screen: true, data: c.toDataURL("image/jpeg", 0.88).split(",")[1] });
    renderAttachments();
    const inp = $("#input");
    if (!inp.value.trim()) { inp.placeholder = tr("Cosa vuoi sapere di questa schermata? (es. spiegami l'errore, riassumi, cosa devo cliccare)"); }
    inp.focus();
  };
  img.onerror = () => toast(tr("Cattura non leggibile"));
  img.src = "data:image/png;base64," + b64;
}
$("#file-input").addEventListener("change", (e) => { addFiles(e.target.files); e.target.value = ""; });
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => { e.preventDefault(); addFiles(e.dataTransfer.files); });

$("#new-chat").addEventListener("click", newChat);
/* ---------- agenti con un ruolo: profili predefiniti (MODES) + quelli creati o modificati (settings.agents) ---------- */
const all$ = (sel) => [...document.querySelectorAll(sel)];
function allAgents() {
  const out = {};
  const custom = state.settings?.agents || {};
  for (const [k, v] of Object.entries(MODES)) out[k] = { ...v, ...(custom[k] || {}), builtin: true };
  for (const [k, v] of Object.entries(custom)) if (!MODES[k]) out[k] = { ...v };
  return out;
}
const agentProfile = (k) => allAgents()[k || "generale"] || allAgents().generale;
function fillModeSelect() {
  const cur = state.chat?.mode || state.settings?.mode || "generale";
  $("#mode-select").innerHTML = Object.entries(allAgents()).map(([k, v]) => `<option value="${k}">${esc(v.name)}</option>`).join("") +
    L`<option value="__manage">⚙ Gestisci agenti…</option>`;
  $("#mode-select").value = allAgents()[cur] ? cur : "generale";
}
function applyAgentTools(a) {
  if (!a?.tools) return;
  for (const [id, on] of Object.entries(a.tools)) {
    const t = document.getElementById(id);
    if (!t || t.disabled || t.checked === !!on) continue;
    t.checked = !!on;
    t.dispatchEvent(new Event("change"));
  }
}
fillModeSelect();
$("#mode-select").addEventListener("change", (e) => {
  if (e.target.value === "__manage") { e.target.value = state.chat?.mode || "generale"; openAgents(); return; }
  if (state.chat) { state.chat.mode = e.target.value; saveChat(); }
  send("save_settings", { settings: { mode: e.target.value }, quiet: true });
  const a = agentProfile(e.target.value);
  applyAgentTools(a);
  toast(L`Agente: ${a.name}`);
});

let agEditing = null;  // chiave dell'agente aperto nel dialogo
function openAgents(key) {
  agEditing = key || state.chat?.mode || "generale";
  renderAgentsDlg();
  $("#agents-dlg").showModal();
}
function renderAgentsDlg() {
  const all = allAgents();
  if (agEditing !== "__new" && !all[agEditing]) agEditing = "generale";
  $("#ag-items").innerHTML = Object.entries(all).map(([k, v]) =>
    `<button type="button" data-ag="${k}" class="${k === agEditing ? "on" : ""}">${esc(v.name)}${v.builtin ? "" : ' <small class="muted">(tuo)</small>'}</button>`).join("") +
    (agEditing === "__new" ? L`<button type="button" class="on">Nuovo agente</button>` : "");
  const a = agEditing === "__new" ? { name: "", prompt: "" } : all[agEditing];
  $("#ag-name").value = a.name || "";
  $("#ag-prompt").value = (a.prompt || "").trim();
  $("#ag-settools").checked = !!a.tools;
  for (const c of all$("#ag-tools input")) c.checked = a.tools ? !!a.tools[c.dataset.t] : !!document.getElementById(c.dataset.t)?.checked;
  $("#ag-tools").classList.toggle("off", !a.tools);
  const edited = a.builtin && !!state.settings.agents?.[agEditing];
  $("#ag-delete").textContent = a.builtin ? tr("Ripristina originale") : tr("Elimina");
  $("#ag-delete").hidden = agEditing === "__new" || (a.builtin && !edited);
}
$("#ag-items").addEventListener("click", (e) => {
  const b = e.target.closest("[data-ag]");
  if (b) { agEditing = b.dataset.ag; renderAgentsDlg(); }
});
$("#ag-new").addEventListener("click", () => { agEditing = "__new"; renderAgentsDlg(); $("#ag-name").focus(); });
$("#ag-settools").addEventListener("change", (e) => $("#ag-tools").classList.toggle("off", !e.target.checked));
function saveAgents(agents) {
  state.settings.agents = agents;
  send("save_settings", { settings: { agents }, quiet: true });
  fillModeSelect();
}
$("#ag-save").addEventListener("click", () => {
  const name = $("#ag-name").value.trim();
  if (!name) { toast(tr("Dai un nome all'agente")); $("#ag-name").focus(); return; }
  const agents = { ...(state.settings.agents || {}) };
  const key = agEditing === "__new" ? "ag_" + uid().slice(0, 8) : agEditing;
  const tools = $("#ag-settools").checked ? Object.fromEntries(all$("#ag-tools input").map((c) => [c.dataset.t, c.checked])) : null;
  agents[key] = { name, prompt: "\n" + $("#ag-prompt").value.trim(), tools };
  saveAgents(agents);
  agEditing = key;
  renderAgentsDlg();
  toast(L`Agente salvato: ${name}`);
});
$("#ag-delete").addEventListener("click", async () => {
  const a = allAgents()[agEditing];
  if (!a) return;
  if (!(await ask(a.builtin ? L`Rimettere "${MODES[agEditing].name}" com'era all'inizio?` : L`Eliminare l'agente "${a.name}"?`, { ok: a.builtin ? tr("Ripristina") : tr("Elimina"), danger: true }))) return;
  const agents = { ...(state.settings.agents || {}) };
  delete agents[agEditing];
  saveAgents(agents);
  if (!a.builtin) {
    if (state.chat?.mode === agEditing) { state.chat.mode = "generale"; saveChat(); fillModeSelect(); }
    agEditing = "generale";
  }
  renderAgentsDlg();
});
$("#think-toggle").addEventListener("change", (e) => send("save_settings", { settings: { think: e.target.checked } }));
$("#notes-toggle").addEventListener("change", (e) => send("save_settings", { settings: { notes_tool: e.target.checked } }));
$("#notes-reindex").addEventListener("click", () => send("notes_reindex"));
// modelli scaricati da Alpaca mentre l'app è aperta: lista aggiornata quando torni sulla finestra
let lastModels = 0;
window.addEventListener("focus", () => { if (Date.now() - lastModels > 5000) { lastModels = Date.now(); send("models"); } });
$("#export-btn").addEventListener("click", (e) => { e.stopPropagation(); $("#export-menu").hidden = !$("#export-menu").hidden; });
document.addEventListener("click", () => { $("#export-menu").hidden = true; });
$("#export-menu").addEventListener("click", (e) => {
  const kind = e.target.dataset.exp;
  if (!kind || !state.chat?.messages.length) return toast(tr("Chat vuota"));
  const name = (state.chat.title || "chat").replace(/[\\/:*?"<>|]+/g, "").slice(0, 50).trim() || "chat";
  if (kind === "md") send("save_file", { name: name + ".md", data: chatMarkdown() });
  if (kind === "pdf") {
    // tutte le sezioni aperte e titolo in cima, poi stampa su PDF
    messagesEl.querySelectorAll("details").forEach((d) => (d.open = true));
    let t = $(".print-title", messagesEl);
    if (!t) { t = document.createElement("div"); t.className = "print-title"; messagesEl.prepend(t); }
    t.textContent = state.chat.title;
    send("export_pdf", { name: name + ".pdf" });
  }
});

function chatMarkdown() {
  const lines = [`# ${state.chat.title || tr("Chat")}`, ""];
  for (const m of state.chat.messages) {
    lines.push(m.role === "user" ? "## 🧑 Tu" : `## 🤖 ${m.model || "assistente"}`, "");
    lines.push(m.role === "assistant" ? expandSteps(m, true) : m.content, "");
  }
  return lines.join("\n");
}

/* memoria usata: stima dal testo, oppure il dato esatto del modello dopo una risposta */
let ctxWarned = null;
function updateCtx(maybeWarn) {
  const el = $("#ctx");
  if (!state.chat?.messages.length) { el.hidden = true; return; }
  el.hidden = false;
  const limit = Number(state.settings.num_ctx) || 16384;
  const est = Math.round(apiMessages(state.chat.messages.length).reduce((n, m) => n + m.content.length, 0) / 3.5) + 400;
  const used = Math.max(est, state.chat.ctx_used || 0);
  const pct = Math.min(100, Math.round((used / limit) * 100));
  $(".fill", el).style.width = pct + "%";
  $(".label", el).textContent = `${pct}%`;
  el.title = L`~${used.toLocaleString(LANG)} di ${limit.toLocaleString(LANG)} token di contesto`;
  el.classList.toggle("warn", pct >= 70 && pct < 90);
  el.classList.toggle("full", pct >= 90);
  if (compactInfo()) el.title += L`\n📝 Compattata: i primi ${compactInfo().upto} messaggi sono un riassunto`;
  el.title += tr("\nClic: compatta ora");
  if (state.compacting?.chat === state.chat.id) $(".label", el).textContent = "📝…";
  if (maybeWarn && pct >= 80 && ctxWarned !== state.chat.id && state.settings.compact_auto === false) {
    ctxWarned = state.chat.id;
    toast(tr("La chat sta riempiendo la memoria: il modello inizierà a dimenticare l'inizio. Compattala (clic sulla barretta) o apri una nuova chat."), 8000);
  }
  return pct;
}

/* ---------- 📝 compattazione della chat ----------
   Quando la memoria passa l'80%, appena finisce la risposta in corso (anche un lavoro lungo dell'agente):
   - gli ultimi messaggi restano interi (circa un quarto della memoria, almeno l'ultimo scambio);
   - quelli prima diventano un riassunto di lavoro strutturato, scritto dal modello; se c'era già un riassunto
     viene aggiornato solo con i messaggi nuovi (a pezzi se sono tanti);
   - in chat resta tutto visibile, con un segno nel punto del taglio. */
const COMPACT_AT = 80;
function compactInfo() {
  const c = state.chat?.compact;
  if (!c) return null;
  if (c.upto > state.chat.messages.length) { delete state.chat.compact; return null; }  // messaggi rigenerati o tolti
  return c;
}
function compactText(m) {
  // il messaggio come testo per chi riassume: gli strumenti con argomenti e risultato accorciato
  if (m.role === "user") {
    const extra = [m.attachments?.length ? `[${m.attachments.length} immagini allegate]` : "", m.pdf ? `[guardava la pagina ${m.pdf.page} del PDF «${m.pdf.name}»]` : "",
      m.ide ? `[nell'editor: ${ideLabel(m.ide)}]` : ""].filter(Boolean).join(" ");
    return (extra ? extra + "\n" : "") + m.content;
  }
  return assistantApi(m).map((x) => {
    if (x.role === "tool") return `[risultato dello strumento]\n${x.content.length > 1500 ? x.content.slice(0, 700) + "\n…\n" + x.content.slice(-600) : x.content}`;
    const calls = (x.tool_calls || []).map((t) => `[usa ${t.function.name}: ${JSON.stringify(t.function.arguments).slice(0, 1500)}]`).join("\n");
    return [x.content, calls].filter(Boolean).join("\n");
  }).join("\n");
}
function compactChat(manual) {
  const chat = state.chat;
  if (!chat || state.compacting) return;
  if (state.streaming) return toast(tr("Compatto alla fine della risposta"));
  const limit = Number(state.settings.num_ctx) || 16384;
  const msgs = chat.messages, prev = compactInfo();
  // i primissimi messaggi (la tua richiesta iniziale e la prima risposta) non si riassumono mai
  const head = prev?.head ?? (msgs[1]?.role === "assistant" ? 2 : 1);
  const start = prev ? prev.upto : head;
  // da dove tenere i messaggi interi: dalla fine indietro fino a ~25% della memoria, partendo da un messaggio tuo
  let tokens = 0, cut = msgs.length;
  for (let i = msgs.length - 1; i > start; i--) {
    tokens += compactText(msgs[i]).length / 3.5;
    if (tokens > limit * 0.25 && msgs.length - i >= 2) break;
    if (msgs[i].role === "user") cut = i;
  }
  if (cut >= msgs.length) cut = msgs.map((m) => m.role).lastIndexOf("user");  // tieni almeno l'ultimo scambio
  if (cut <= start) {
    if (manual) toast(tr("Niente da compattare: la chat è già al minimo (ultimo scambio + riassunto)"), 4000);
    return;
  }
  const items = msgs.slice(start, cut).filter((m) => m.content || m.role === "user").map((m) => ({ role: m.role, text: compactText(m) }));
  state.compacting = { chat: chat.id, cid: uid(), upto: cut, prevUpto: start, head };
  const context = msgs.slice(0, head).map((m) => (m.role === "user" ? "UTENTE: " : "ASSISTENTE: ") + compactText(m).slice(0, 3000)).join("\n\n");
  send("compact", { cid: state.compacting.cid, model: chat.model, previous: prev?.summary || "", items, context });
  placeCompactMark();
  updateCtx();
  toast(manual ? tr("Compatto la chat…") : tr("Memoria all'80%: compatto la chat (i messaggi restano tutti visibili)…"), 4000);
}
function compactDone(msg) {
  const c = state.compacting;
  if (!c || c.cid !== msg.cid) return;
  state.compacting = null;
  const compact = { upto: c.upto, head: c.head, summary: msg.summary, time: Date.now() };
  if (msg.error) { toast(tr("Compattazione non riuscita: ") + msg.error, 6000); }
  else if (state.chat?.id === c.chat) {
    const before = updateCtx();
    compact.count = (state.chat.compact?.count || 0) + 1;
    state.chat.compact = compact;
    state.chat.ctx_used = 0;   // il dato del modello era per la chat intera: si riparte dalla stima
    const after = updateCtx();
    saveChat();
    toast(L`📝 Chat compattata: memoria ${before}% → ${after}%`, 4000);
  } else {
    // sei passato a un'altra chat: il riassunto si aggiunge al suo file, senza toccare i messaggi
    send("chat_set_compact", { id: c.chat, compact });
  }
  if (state.chat?.id === c.chat) placeCompactMark();
}
function placeCompactMark() {
  document.querySelectorAll(".compact-mark").forEach((e) => e.remove());
  const chat = state.chat;
  const busy = state.compacting?.chat === chat?.id ? state.compacting : null;
  const cp = compactInfo();
  const upto = busy ? busy.upto : cp?.upto;
  if (!upto) return;
  const at = messagesEl.querySelector(`.msg[data-index="${upto}"]`);
  if (!at) return;
  const d = document.createElement("div");
  d.className = "compact-mark";
  d.innerHTML = busy ? L`<div class="cm-line"><span>📝 Riassumo i messaggi sopra… ${busy.step ? `(${busy.step}/${busy.total})` : ""}</span></div>`
    : L`<details><summary class="cm-line"><span>📝 Conversazione compattata qui: il modello vede intera la tua richiesta iniziale, ` +
      L`i messaggi ${(cp.head || 0) + 1}–${upto} come riassunto, da qui in giù tutto intero</span></summary>` +
      `<div class="md cm-body">${renderMarkdown(cp.summary)}</div>` +
      L`<div class="cm-acts"><button type="button" data-cm="undo" title="Il modello tornerà a ricevere i messaggi originali (se ci stanno)">Annulla compattazione</button></div></details>`;
  at.before(d);
  d.querySelector("[data-cm=undo]")?.addEventListener("click", () => {
    delete state.chat.compact; state.chat.ctx_used = 0; saveChat(); placeCompactMark(); updateCtx();
    toast(tr("Compattazione annullata"));
  });
}
// conferme e domande piccole, vicino al pulsante cliccato (niente finestre che coprono tutto)
let askAnchor = null;
document.addEventListener("pointerdown", (e) => { if (!e.target.closest?.("#ask-pop")) askAnchor = e.target.closest?.("button, .chat-item, [data-ci]") || e.target; }, true);
function ask(text, { ok = "OK", danger = false, input = null, cancel = null, empty = false } = {}) {
  $("#ask-pop")?._done(null);
  return new Promise((resolve) => {
    const pop = document.createElement("div");
    pop.id = "ask-pop";
    pop.innerHTML = `<div class="ask-text">${esc(text).replace(/\n/g, "<br>")}</div>` +
      (input !== null ? `<input type="text" class="ask-input">` : "") +
      `<div class="ctx-pop-btns"><button type="button" data-ap="no">${esc(cancel || tr("Annulla"))}</button>` +
      `<button type="button" class="primary${danger ? " danger" : ""}" data-ap="ok">${esc(ok)}</button></div>`;
    const inp = $(".ask-input", pop);
    if (inp) inp.value = input;
    const done = (v) => { pop.remove(); document.removeEventListener("pointerdown", outside, true); document.removeEventListener("keydown", key, true); resolve(v); };
    pop._done = done;
    const val = () => (inp ? inp.value.trim() || (empty ? "" : null) : true);   // empty: casella vuota = risposta valida
    const outside = (e) => { if (!pop.contains(e.target)) done(inp ? null : false); };
    const key = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done(inp ? null : false); }
      else if (e.key === "Enter" && (inp ? document.activeElement === inp : true)) { e.preventDefault(); e.stopPropagation(); done(val()); }
    };
    pop.addEventListener("click", (e) => {
      e.stopPropagation();
      const b = e.target.closest("[data-ap]");
      if (b) done(b.dataset.ap === "ok" ? val() : (inp ? null : false));
    });
    // dentro una finestra modale aperta (Dati, Modelli…), altrimenti resterebbe dietro e non si potrebbe cliccare
    const host = [...document.querySelectorAll("dialog[open]")].pop();
    (host || document.body).appendChild(pop);
    // dentro una finestra il riquadro viene tagliato ai suoi bordi: deve starci dentro tutto
    const b = host ? host.getBoundingClientRect() : { left: 0, top: 0, right: innerWidth, bottom: innerHeight, width: innerWidth };
    if (host) pop.style.maxWidth = Math.max(160, b.width - 16) + "px";
    let a = askAnchor && document.body.contains(askAnchor) && askAnchor.getBoundingClientRect();
    if (a && !a.width && askAnchor.parentElement) a = askAnchor.parentElement.getBoundingClientRect();
    const w = pop.offsetWidth, h = pop.offsetHeight;
    let x = (b.left + b.right) / 2 - w / 2, y = b.top + (b.bottom - b.top) / 3 - h / 2;
    if (a && a.width) {
      x = a.left + a.width / 2 - w / 2;
      y = a.bottom + 6 + h > b.bottom - 8 ? a.top - h - 6 : a.bottom + 6;
    }
    x = Math.min(Math.max(b.left + 8, x), b.right - w - 8);
    y = Math.min(Math.max(b.top + 8, y), b.bottom - h - 8);
    pop.style.left = x + "px"; pop.style.top = y + "px";
    setTimeout(() => { document.addEventListener("pointerdown", outside, true); document.addEventListener("keydown", key, true); (inp || $("[data-ap=ok]", pop)).focus(); inp?.select(); }, 0);
  });
}
// clic sulla barretta: un piccolo riquadro sotto, non una finestra che copre tutto
$("#ctx").addEventListener("click", (e) => {
  e.stopPropagation();
  if (!state.chat?.messages.length) return;
  let pop = $("#ctx-pop");
  if (pop) { pop.remove(); return; }
  const cp = compactInfo();
  pop = document.createElement("div");
  pop.id = "ctx-pop";
  pop.innerHTML = L`<div><b>Memoria della chat</b></div><div class="muted small">${esc($("#ctx").title.split("\n")[0])}` +
    (cp ? L`<br>Già compattata una volta: i messaggi ${(cp.head || 0) + 1}–${cp.upto} sono un riassunto.` : "") + `</div>` +
    L`<div class="muted small">Compattare: la tua richiesta iniziale e gli ultimi messaggi restano interi, quelli in mezzo diventano un riassunto per il modello. In chat vedi sempre tutto.</div>` +
    L`<div class="ctx-pop-btns"><button type="button" data-cp="no">Annulla</button><button type="button" class="primary" data-cp="go"${state.compacting || state.streaming ? " disabled" : ""}>📝 Compatta ora</button></div>`;
  document.body.appendChild(pop);
  const r = $("#ctx").getBoundingClientRect();
  pop.style.top = r.bottom + 6 + "px";
  pop.style.right = Math.max(8, innerWidth - r.right) + "px";
  pop.addEventListener("click", (ev) => {
    ev.stopPropagation();
    const b = ev.target.closest("[data-cp]");
    if (!b) return;
    pop.remove();
    if (b.dataset.cp === "go") compactChat(true);
  });
});
document.addEventListener("click", () => $("#ctx-pop")?.remove());
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("#ctx-pop")?.remove(); });
$("#tools-toggle").addEventListener("change", (e) => send("save_settings", { settings: { tools: e.target.checked } }));
$("#images-toggle").addEventListener("change", (e) => send("save_settings", { settings: { images_tool: e.target.checked } }));
// 🎨 grigio (generazione non installata): un clic propone di scaricarla, con l'avanzamento nella finestra dei modelli
$("#images-toggle").closest("label").addEventListener("click", (e) => {
  if (!$("#images-toggle").disabled) return;
  e.preventDefault();
  ask(tr("La generazione di immagini non è installata. Scarico il programma (stable-diffusion.cpp) e i modelli? Sono circa 6,7 GB; serve una scheda video da 8 GB o un Mac con chip Apple."),
    { ok: tr("Scarica") }).then((y) => { if (y) { openModels(); send("imagegen_install"); } });
});
$("#web-toggle").addEventListener("change", (e) => send("save_settings", { settings: { web_tool: e.target.checked } }));
$("#ask-toggle").addEventListener("change", (e) => send("save_settings", { settings: { ask_tool: e.target.checked } }));
$("#plan-toggle").addEventListener("change", (e) => send("save_settings", { settings: { plan_tool: e.target.checked } }));
/* segnaposto corto quando la casella è stretta, così non va a capo tagliato */
new ResizeObserver(() => renderResearchBtn()).observe($("#input"));
/* ---------- 🗂 Dati e spazio: la cartella dei dati spiegata (datamgr.py) ---------- */
const mbs = (b) => b >= 1e9 ? (b / 1e9).toFixed(1) + " GB" : b >= 1e6 ? (b / 1e6).toFixed(1) + " MB" : b ? Math.max(1, Math.round(b / 1e3)) + " KB" : "0";
let ddFilter = "unused";
function openData() {
  $("#data-dlg").showModal();
  if (!state.dataInfo) $("#dd-parts").innerHTML = L`<p class="muted">Carico…</p>`;
  send("data_info");
}
function renderData() {
  const d = state.dataInfo;
  if (!d || !$("#data-dlg")) return;
  $("#dd-where").innerHTML = L`Cartella: <code>${esc(d.folder)}</code> · in tutto <b>${mbs(d.total)}</b>`;
  // le parti piccole da tenere (impostazioni, ricordi, categorie) in una riga sola; le parti vuote non si mostrano
  const keep = d.parts.filter((p) => p.how === "keep");
  const parts = d.parts.filter((p) => p.how !== "keep" && (p.size > 0 || p.how === "chat"));
  if (keep.length) parts.push({ how: "keep", label: keep.map((p) => tr(p.label)).join(", "), size: keep.reduce((t, p) => t + p.size, 0),
    desc: tr("Impostazioni e ricordi: da non togliere."), path: d.folder, raw: true });
  const maxSize = Math.max(...parts.map((p) => p.size), 1);
  $("#dd-parts").innerHTML = parts.map((p) => {
    let act = "", extra = "";
    if (p.how === "items") {
      extra = p.count ? L` · ${p.count}` + (p.unused ? L`, <b>${p.unused} non usati</b> (${mbs(p.unused_size)})` : "") : "";
    } else if (p.how === "chat") extra = ` · ${p.count}`;
    if (p.how === "rebuild" || p.how === "log") act = `<button type="button" data-ddtrash="${esc(p.path)}">${tr("🗑 Togli")}</button>`;
    const tag = p.how === "keep" ? `<span class="dd-keep">${tr("da tenere")}</span>` : "";
    return `<div class="dd-part"><div class="dd-bar" style="width:${Math.max(2, (100 * p.size) / maxSize)}%"></div>` +
      `<div class="dd-row"><b>${esc(p.raw ? p.label : tr(p.label))}</b>${tag}<span class="muted">${mbs(p.size)}${extra}</span>` +
      `<span class="spacer"></span>${act}<button type="button" data-ddopen="${esc(p.path)}" title="${esc(tr("Mostra nella cartella"))}">📂</button></div>` +
      `<div class="muted small">${esc(tr(p.desc))}</div></div>`;
  }).join("");
  const kinds = { files: tr("Allegato"), docs: tr("Documento"), outputs: tr("Creato dal modello"), images: tr("Immagine") };
  const items = d.items.filter((i) => ddFilter === "all" || !i.chats.length).sort((a, b) => b.size - a.size);
  const unused = d.items.filter((i) => !i.chats.length);
  $("#dd-items").innerHTML = (ddFilter === "unused" && unused.length
      ? `<div class="dd-all"><span class="muted">${L`${unused.length} oggetti, ${mbs(unused.reduce((t, i) => t + i.size, 0))}`}</span>` +
        `<button type="button" class="danger" data-ddall>${tr("🗑 Metti tutti nel cestino")}</button></div>` : "") +
    (items.length ? items.map((i) => {
      const when = i.date ? new Date(i.date * 1000).toLocaleDateString() : "";
      const used = i.chats.length
        ? L`usato da: ${i.chats.map((c) => `<a href="#" data-ddchat="${esc(c.id)}">${esc(c.title)}</a>`).join(", ")}`
        : `<span class="dd-unused">${tr("nessuna chat lo usa")}</span>`;
      const name = i.kind === "files" && i.inside.length ? i.inside.join(", ") : i.name;
      return `<div class="dd-item"><div class="dd-main"><b title="${esc(i.path)}">${esc(name)}</b>` +
        `<div class="muted small">${esc(kinds[i.kind] || i.kind)} · ${mbs(i.size)} · ${esc(when)} · ${used}</div></div>` +
        `<button type="button" data-ddopen="${esc(i.path)}" title="${esc(tr("Mostra nella cartella"))}">📂</button>` +
        `<button type="button" data-ddtrash="${esc(i.path)}" title="${esc(tr("Sposta nel cestino"))}">🗑</button></div>`;
    }).join("") : `<p class="muted">${ddFilter === "unused" ? tr("Niente da togliere: ogni allegato è usato da una chat.") : tr("Nessun allegato.")}</p>`);
}
$("#data-dlg").addEventListener("click", (e) => {
  const t = e.target.closest("[data-f],[data-ddopen],[data-ddtrash],[data-ddall],[data-ddchat],#dd-open");
  if (!t) return;
  if (t.dataset.f) {
    ddFilter = t.dataset.f;
    $("#dd-filter").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === t));
    return renderData();
  }
  if (t.id === "dd-open") return send("data_open", {});
  if (t.dataset.ddopen) return send("data_open", { path: t.dataset.ddopen });
  if (t.dataset.ddchat !== undefined) {
    e.preventDefault();
    $("#data-dlg").close();
    return send("load_chat", { id: t.dataset.ddchat });
  }
  const d = state.dataInfo;
  if (t.dataset.ddall !== undefined) {
    const un = d.items.filter((i) => !i.chats.length);
    return ask(L`Mettere nel cestino ${un.length} oggetti che nessuna chat usa (${mbs(un.reduce((x, i) => x + i.size, 0))})?`, { ok: tr("🗑 Nel cestino"), danger: true })
      .then((y) => y && send("data_trash", { paths: un.map((i) => i.path) }));
  }
  if (t.dataset.ddtrash) {
    const it = d.items.find((i) => i.path === t.dataset.ddtrash) || d.parts.find((p) => p.path === t.dataset.ddtrash);
    const warn = it?.chats?.length ? " " + L`Lo usa ancora: ${it.chats.map((c) => c.title).join(", ")}.` : "";
    return ask(L`Mettere nel cestino «${it?.label ? tr(it.label) : it?.name || ""}»?` + warn, { ok: tr("🗑 Nel cestino"), danger: true })
      .then((y) => y && send("data_trash", { paths: [t.dataset.ddtrash] }));
  }
});

/* ---------- ⚙ Gestisci modelli: elenco, scarica, elimina, motore senza Alpaca (models_mgr.py) ---------- */
const isEmbed = (m) => /embed|nomic-bert|bge-|minilm/i.test(m);
const gb = (b) => (b / 1e9).toFixed(b > 1e10 ? 0 : 1) + " GB";
const pulling = {};  // nome -> {status, done, total}
let mdInfo = null;
function openModels() {
  $("#models-dlg").showModal();
  if (!mdInfo) $("#md-list").innerHTML = L`<p class="muted">Carico…</p>`;
  send("models_info");
  if (!msearch.done) modelSearch();
}

/* ricerca tra i modelli aperti (libreria di Ollama + GGUF su Hugging Face) */
const msearch = { seq: 0, q: "", src: "all", page: 1, results: [], more: false, open: {}, variants: {}, vram: 0, done: false };
const CAP_LABEL = { vision: tr("vede immagini"), tools: "strumenti", thinking: "ragiona", embedding: tr("ricerca appunti"), audio: "audio", cloud: tr("solo cloud") };
const FIT = { gpu: ["🟢", tr("sta tutto nella scheda video")], split: ["🟡", tr("in parte sul processore: più lento")], no: ["🔴", tr("troppo grande per questo PC")] };
const fmtN = (n) => n >= 1e6 ? (n / 1e6).toFixed(1) + " M" : n >= 1e3 ? Math.round(n / 1e3) + " k" : String(n || 0);
let msTimer;
function modelSearch(page = 1) {
  msearch.done = true;
  msearch.q = $("#md-q").value.trim();
  msearch.page = page;
  if (page === 1) $("#md-results").innerHTML = L`<p class="muted">Cerco…</p>`;
  send("model_search", { q: msearch.q, source: msearch.src, page, seq: ++msearch.seq });
}
$("#md-q").addEventListener("input", () => { clearTimeout(msTimer); msTimer = setTimeout(() => modelSearch(), 450); });
$("#md-q").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); clearTimeout(msTimer); modelSearch(); } });
$("#md-src").addEventListener("click", (e) => {
  const b = e.target.closest("[data-src]");
  if (!b) return;
  msearch.src = b.dataset.src;
  for (const x of $("#md-src").children) x.classList.toggle("on", x === b);
  modelSearch();
});
function modelSearchResults(msg) {
  if (msg.seq !== msearch.seq) return;
  msearch.vram = msg.vram;
  const res = msg.results.filter((r) => !r.caps.includes("cloud") || r.sizes.length);
  // Ollama prima (pronti all'uso), poi Hugging Face; dentro, per download
  if (msg.page === 1) msearch.results = res.sort((a, b) => (a.source === b.source ? b.downloads - a.downloads : a.source === "ollama" ? -1 : 1));
  else msearch.results.push(...res);
  msearch.more = msg.more;
  $("#md-fitnote").textContent = (msg.vram ? L`Scheda video da ${Math.round(msg.vram)} GB, ${Math.round(msg.ram)} GB di RAM. ` : "") +
    tr("Apri un modello per vederne le versioni: 🟢 sta tutto nella scheda video (veloce) · 🟡 in parte sul processore (più lento) · 🔴 troppo grande.");
  renderModelResults(msg.errors);
}
function renderModelResults(errors = []) {
  const installed = new Set((mdInfo?.models || []).map((m) => m.name));
  const box = $("#md-results");
  if (!msearch.results.length) {
    box.innerHTML = `<p class="muted">${errors.length ? tr("Ricerca non riuscita: ") + esc(errors.join("; ")) : tr("Nessun modello trovato.")}</p>`;
    return;
  }
  box.innerHTML = msearch.results.map((r, i) => {
    const key = r.source + ":" + r.name, open = msearch.open[key];
    const caps = r.caps.map((c) => `<span class="pill cap">${esc(CAP_LABEL[c] || c)}</span>`).join("");
    const sizes = r.sizes.map((s) => `<span class="pill size">${esc(s)}</span>`).join("");
    let vhtml = "";
    if (open) {
      const v = msearch.variants[key];
      if (!v) vhtml = L`<div class="muted small md-vars">Carico le versioni…</div>`;
      else if (v.error) vhtml = `<div class="danger-text small md-vars">${esc(v.error)}</div>`;
      else if (!v.list.length) vhtml = L`<div class="muted small md-vars">Nessuna versione scaricabile (forse è solo nel cloud o ha più file).</div>`;
      else {
        // consigliata: la più grande (migliore) che sta tutta nella scheda video, escluse quelle non compresse
        const ok = v.list.filter((x) => x.fit === "gpu" && !/(bf16|fp16|f16|f32)/i.test(x.name) && !x.name.endsWith(":latest"));
        const best = ok.sort((a, b) => b.size - a.size)[0]?.name ||
          v.list.filter((x) => x.fit === "split" && !/(bf16|fp16|f16|f32)/i.test(x.name) && !x.name.endsWith(":latest")).sort((a, b) => a.size - b.size)[0]?.name;
        // modelli "a esperti" (es. 30b-a3b): anche divisi con il processore restano abbastanza veloci
        const moe = v.list.some((x) => /[-_:]a\d+(\.\d+)?b\b/i.test(x.name)) || /-a\d+b/i.test(r.name);
        vhtml = `<div class="md-vars">` + v.list.map((x) => {
          const have = installed.has(x.name) || installed.has(x.name + ":latest");
          const f = x.fit === "split" && moe ? ["🟡", tr("in parte sul processore: è un modello a esperti, resta abbastanza veloce")] : FIT[x.fit] || ["", ""];
          return `<div class="md-var${x.name === best ? " best" : ""}"><span class="fit" title="${f[1]}">${f[0]}</span>` +
            `<span class="vname">${esc(r.source === "hf" ? x.quant : x.name.split(":")[1] || x.name)}${x.name === best ? ' <span class="pill ok">consigliata</span>' : ""}</span>` +
            `<span class="muted small">${x.size ? x.size.toFixed(1) + " GB" : ""}${x.usage && x.usage !== x.size ? " · ~" + x.usage.toFixed(1) + tr(" GB in memoria") : ""}${x.ctx ? " · contesto " + esc(x.ctx) : ""}</span>` +
            (have ? L`<span class="pill ok">c'è già</span>` : L`<button type="button" data-md="pull" data-name="${esc(x.name)}" data-fit="${x.fit}">Scarica</button>`) + `</div>`;
        }).join("") + `</div>`;
      }
    }
    return `<div class="md-res${open ? " open" : ""}"><button type="button" class="md-res-head" data-md="variants" data-i="${i}">` +
      `<span class="md-res-name"><b>${esc(r.name)}</b> <span class="pill src-${r.source}">${r.source === "hf" ? "Hugging Face" : "Ollama"}</span>${caps}${sizes}</span>` +
      `<span class="muted small md-res-desc">${esc(r.desc)}</span>` +
      `<span class="muted small">⤓ ${fmtN(r.downloads)}${r.updated ? " · " + esc(r.updated) : ""} ${open ? "▴" : "▾"}</span></button>${vhtml}</div>`;
  }).join("") + (msearch.more ? L`<button type="button" class="md-moreres" data-md="morere">Altri risultati</button>` : "") +
    (errors.length ? L`<p class="muted small">Non raggiungibile: ${esc(errors.join("; "))}</p>` : "");
}
function modelVariants(msg) {
  const key = msg.source + ":" + msg.name;
  msearch.variants[key] = msg.error ? { error: msg.error } : { list: msg.variants };
  renderModelResults();
}
function renderModelsDlg(info) {
  if (info) mdInfo = info;
  info = mdInfo;
  if (!info) return;
  if (info.error) { $("#md-list").innerHTML = L`<p class="muted">Motore non raggiungibile: ${esc(info.error)}</p>`; return; }
  if (info.external) {     // LM Studio, llama.cpp, Jan…: i modelli si gestiscono nel loro programma
    $("#md-engine").innerHTML = L`<div><b>Motore</b> ${esc(info.name)}<div class="muted small">${esc(info.url)}</div></div>` +
      L`<p class="muted small">Con un server esterno i modelli si scaricano e si caricano nel suo programma; qui vedi quelli che offre. Per tornare al motore integrato: Impostazioni → Modello → Motore.</p>` +
      L`<div class="md-eng-btns"><button type="button" data-md="refresh">↻</button></div>`;
    $("#md-list").innerHTML = info.models.map((m) => `<div class="md-row"><div class="md-name"><b>${esc(m.name)}</b>` +
      `${m.name === state.settings.model ? L` <span class="pill">predefinito</span>` : ""}</div></div>`).join("") || L`<p class="muted">Il server non offre modelli: caricane uno nel suo programma.</p>`;
    $("#md-sugg").innerHTML = "";
    return;
  }
  const g = info.gpu;
  $("#md-engine").innerHTML =
    L`<div><b>Motore</b> Ollama ${esc(info.version || "?")} ${info.standalone ? '<span class="pill ok">indipendente</span>' : tr('<span class="pill">usa i file di Alpaca</span>')}` +
    L`<div class="muted small">${esc(shortPath(info.engine_bin))}<br>modelli in ${esc(shortPath(info.models_dir))}</div></div>` +
    (g ? L`<div class="vram"><b>Scheda video</b> ${esc(g.name.replace("NVIDIA GeForce ", ""))}<div class="vbar"><div style="width:${Math.round(100 * g.used / g.total)}%"></div></div>` +
      L`<span class="muted small">${(g.used / 1024).toFixed(1)} di ${(g.total / 1024).toFixed(1)} GB usati</span></div>` : "") +
    `<div class="md-eng-btns">` + (info.standalone ? "" : L`<button type="button" data-md="standalone" class="primary" title="Copia il motore e sposta i modelli in ~/.local/share/studiolo: dopo Alpaca non serve più">Rendi indipendente da Alpaca</button>`) +
    L`<button type="button" data-md="check">Cerca aggiornamenti del motore</button><button type="button" data-md="refresh">↻</button></div>`;
  const installed = new Set(info.models.map((m) => m.name));
  $("#md-list").innerHTML = info.models.map((m) => `<div class="md-row${m.loaded ? " loaded" : ""}">` +
    `<div class="md-name"><b>${esc(mname(m.name))}</b>${mname(m.name) !== m.name ? ` <span class="muted small">${esc(m.name)}</span>` : ""}${m.name === state.settings.model ? L` <span class="pill">predefinito</span>` : ""}${m.embedding || isEmbed(m.name) ? tr(' <span class="pill">per la ricerca negli appunti</span>') : ""}` +
    `<div class="muted small">${[m.params, m.quant, gb(m.size), m.loaded ? L`in memoria: ${gb(m.vram)} sulla GPU` : ""].filter(Boolean).map(esc).join(" · ")}</div></div>` +
    (m.loaded ? L`<button type="button" data-md="unload" data-name="${esc(m.name)}" title="Libera la memoria della scheda video">Scarica dalla memoria</button>` : "") +
    (m.embedding || isEmbed(m.name) ? "" : L`<button type="button" data-md="rename" data-name="${esc(m.name)}" title="Il nome che vedi nella barra della chat; quello vero resta collegato">Rinomina</button>`) +
    L`<button type="button" data-md="delete" data-name="${esc(m.name)}" class="danger-text">Elimina</button></div>`).join("") ||
    L`<p class="muted">Nessun modello: scaricane uno qui sotto.</p>`;
  $("#md-sugg").innerHTML = info.suggested.map((x) => `<button type="button" class="md-s" data-md="pull" data-name="${esc(x.name)}"${installed.has(x.name) || installed.has(x.name + ":latest") ? " disabled" : ""}>` +
    `<b>${esc(x.name)}</b><span class="muted small">${esc(x.desc)} · ${esc(x.size)}</span>${installed.has(x.name) || installed.has(x.name + ":latest") ? tr('<span class="pill ok">c\'è già</span>') : ""}</button>`).join("");
  renderPulls();
}
function renderPulls() {
  let box = $("#md-pulls");
  if (!box) { $("#md-list").insertAdjacentHTML("afterend", `<div id="md-pulls"></div>`); box = $("#md-pulls"); }
  // si aggiorna sul posto (testo e barra): rifare tutto ogni 0,3 s faceva sparire «Annulla» sotto il mouse prima del clic
  for (const row of [...box.children]) if (!(row.dataset.name in pulling)) row.remove();
  for (const [n, p] of Object.entries(pulling)) {
    let row = [...box.children].find((r) => r.dataset.name === n);
    if (!row) {
      row = document.createElement("div");
      row.className = "md-row pull"; row.dataset.name = n;
      row.innerHTML = `<div class="md-name"><b>${esc(n)}</b><div class="muted small pst"></div><div class="vbar"><div></div></div></div>` +
        L`<button type="button" data-md="pullstop" data-name="${esc(n)}">Annulla</button>`;
      box.appendChild(row);
    }
    pullProgressInto(row, p);
  }
}
function pullProgressInto(el, p) {
  const pct = p.total ? Math.round(100 * p.done / p.total) : 0;
  $(".pst", el).textContent = (p.stopping ? tr("annullo…") : p.status || "") + (p.total ? ` · ${gb(p.done)} / ${gb(p.total)} · ${pct}%` : "");
  $(".vbar > div", el).style.width = pct + "%";
  const b = $("[data-md=pullstop],[data-wz=pullstop]", el);
  if (b) b.disabled = !!p.stopping;
}
function stopPull(name) {
  if (pulling[name]) pulling[name].stopping = true;
  send("model_pull_stop", { name });
  renderPulls(); renderWzModel();
}
/* ---------- primo avvio guidato: lingua, modello, cosa serve, prime prove ---------- */
const WZ_LAST = 3;
const wz = { step: 0, shown: false };
const WZ_TRY = [tr("Spiegami la trasformata di Fourier con un esempio e un grafico"),
  tr("Crea un foglio Excel per le spese del mese, con categorie e totali"),
  tr("Traduci in inglese il documento che ti allego, mantenendo il formato")];
function wzPick(gpu) {
  const gb = gpu ? gpu.total / 1024 : 0;
  return gb >= 20 ? "gemma4:26b" : gb >= 10 ? "gemma4:12b" : "gemma4:e4b";
}
function renderWzModel() {
  const box = $("#wz-model");
  if (!$("#welcome").open || !box) return;
  const eng = $("#engine-status");
  if (state.models?.length) {
    box.innerHTML = L`✓ Pronto: hai già <b>${esc(state.models.join(", "))}</b>.` + "<br>" +
      tr("Lo cambi quando vuoi dal menu accanto al pulsante Invia.");
    return;
  }
  if (eng.classList.contains("err")) {
    box.innerHTML = L`Il motore non risponde: ${linkify(eng.textContent)}` +
      (state.settings?.backend && state.settings.backend !== "ollama" ? "" :
        `<br>${tr("Studiolo usa Ollama per far girare i modelli: installalo, aprilo e torna qui.")}` +
        `<br><a class="btn primary" href="https://ollama.com/download">${tr("🌐 Scarica Ollama (ollama.com/download)")}</a> `) +
      `<button type="button" data-wz="models">${tr("Apri Modelli e motore")}</button>`;
    return;
  }
  if (mdInfo?.external) {
    box.innerHTML = L`I modelli li gestisce ${esc(mdInfo.name)}: caricane uno lì e torna qui.`;
    return;
  }
  const pick = wzPick(mdInfo?.gpu);
  const size = (mdInfo?.suggested || []).find((x) => x.name === pick)?.size || "";
  const p = pulling[pick];
  const live = box.querySelector(".wz-pull");
  if (p && live && live.dataset.name === pick) return pullProgressInto(live, p);   // solo la barra: «Annulla» resta cliccabile
  box.innerHTML = (mdInfo?.gpu ? L`La tua scheda video: ${esc(mdInfo.gpu.name)} (${Math.round(mdInfo.gpu.total / 1024)} GB).` + " "
    : tr("Non vedo una scheda NVIDIA: parto dal modello più leggero.") + " ") +
    L`Ti consiglio <b>${pick}</b> (${size}).` +
    (p ? `<div class="wz-pull" data-name="${pick}"><div class="vbar"><div></div></div><div class="wz-pull-row"><small class="muted pst"></small>` +
         `<button type="button" data-wz="pullstop" data-name="${pick}">${tr("✕ Annulla")}</button></div></div>`
      : `<br><button type="button" class="primary" data-wz="pull" data-name="${pick}">${tr("Scarica")}</button> ` +
        `<button type="button" data-wz="models">${tr("Altri modelli…")}</button>`);
  const nl = box.querySelector(".wz-pull");
  if (nl && p) pullProgressInto(nl, p);
}
function wzShow(step) {
  wz.step = Math.max(0, Math.min(WZ_LAST, step));
  try { localStorage.setItem("wz_step", String(wz.step)); } catch {}
  document.querySelectorAll("#welcome section").forEach((s) => s.classList.toggle("on", +s.dataset.step === wz.step));
  document.querySelectorAll("#welcome .wz-dots span").forEach((d, i) => d.classList.toggle("on", i === wz.step));
  $("#wz-back").hidden = wz.step === 0;
  $("#wz-next").textContent = wz.step === WZ_LAST ? tr("Inizia") : tr("Avanti");
  document.querySelectorAll("#wz-lang button").forEach((b) => b.classList.toggle("on", b.dataset.lang === LANG));
  if (wz.step === 1) { renderWzModel(); send("models_info"); }
  if (wz.step === 2) {
    send("pylibs_info");
    wzDone("web", !!state.settings.web_tool);
    wzDone("notes", !!(state.settings.notes_folders || []).length);
    wzDone("images", !$("#images-toggle").disabled);
  }
  if (wz.step === 3) $(".wz-try").innerHTML = WZ_TRY.map((t) => `<button type="button" data-wz="try">${esc(t)}</button>`).join("");
}
function wzDone(what, done = true) {
  const b = $(`#welcome [data-wz="${what}"]`);
  if (!b || !done) return;
  b.closest(".wz-tile").classList.add("done");
  b.textContent = "✓ " + tr("Fatto");
}
function openWelcome(step = 0) {
  wz.shown = true;
  if (!$("#welcome").open) $("#welcome").showModal();
  wzShow(step);
}
function finishWelcome() {
  try { localStorage.removeItem("wz_step"); } catch {}
  state.settings.welcome_done = true;
  send("save_settings", { settings: { welcome_done: true } });
  if ($("#welcome").open) $("#welcome").close();
}
$("#wz-next").addEventListener("click", () => (wz.step === WZ_LAST ? finishWelcome() : wzShow(wz.step + 1)));
$("#wz-back").addEventListener("click", () => wzShow(wz.step - 1));
$("#wz-skip").addEventListener("click", finishWelcome);
$("#welcome").addEventListener("cancel", (e) => { e.preventDefault(); finishWelcome(); });
$("#s-welcome").addEventListener("click", () => { $("#settings").close(); openWelcome(0); });
$("#wz-lang").addEventListener("click", (e) => {
  const b = e.target.closest("[data-lang]");
  if (!b) return;
  if (b.dataset.lang === LANG) { wzShow(1); return; }
  try { localStorage.setItem("wz_step", "1"); } catch {}
  send("save_settings", { settings: { ui_lang: b.dataset.lang } });
  setTimeout(() => setLang(b.dataset.lang), 200);
});
$("#welcome").addEventListener("click", (e) => {
  const b = e.target.closest("[data-wz]");
  if (!b) return;
  switch (b.dataset.wz) {
    case "pull": startPull(b.dataset.name); renderWzModel(); break;
    case "pullstop": stopPull(b.dataset.name); break;
    case "models": openModels(); break;
    case "notes": send("notes_add_folder"); break;
    case "pylibs": installPylibs(); wzDone("pylibs"); break;
    case "web":
      $("#web-toggle").checked = true; state.settings.web_tool = true;
      send("save_settings", { settings: { web_tool: true } }); wzDone("web"); break;
    case "images":
      ask(tr("La generazione di immagini non è installata. Scarico il programma (stable-diffusion.cpp) e i modelli? Sono circa 6,7 GB; serve una scheda video da 8 GB o un Mac con chip Apple."),
        { ok: tr("Scarica") }).then((y) => { if (y) { openModels(); send("imagegen_install"); wzDone("images"); } });
      break;
    case "try": {
      const inp = $("#input");
      finishWelcome();
      if (!state.chat) newChat();
      inp.value = b.textContent; autoGrow(); inp.focus();
      break;
    }
  }
});
function maybeWelcome() {
  if (wz.shown || state.settings.welcome_done || !state.chats || state.chats.length) return;
  let step = 0;
  try { step = +localStorage.getItem("wz_step") || 0; } catch {}
  openWelcome(step);
}

function modelPullProgress(msg) {
  if (msg.finished) { delete pulling[msg.name]; toast(`${msg.name}: ${msg.status}`, 4000); }
  else pulling[msg.name] = { status: msg.status, done: msg.done, total: msg.total, stopping: pulling[msg.name]?.stopping };
  renderPulls();
  renderWzModel();
}
function engineJob(msg) {
  const box = $("#md-job");
  box.hidden = false;
  const pct = msg.total ? Math.round(100 * msg.done_bytes / msg.total) : null;
  const live = box.querySelector("[data-md=jobstop]");
  if (live && pct !== null && !msg.done) {          // sul posto, così «Annulla» resta cliccabile
    box.querySelector(".jt").textContent = msg.text;
    box.querySelector(".vbar > div").style.width = pct + "%";
    return;
  }
  box.innerHTML = `<span class="jt ${msg.error ? "danger-text" : ""}">${esc(msg.text)}</span>` + (pct !== null && !msg.done ? L`<div class="vbar"><div style="width:${pct}%"></div></div><button type="button" data-md="jobstop">Annulla</button>` : "");
  if (msg.done) toast(msg.text, 6000);
}
$("#models-dlg").addEventListener("click", (e) => {
  const b = e.target.closest("[data-md]");
  if (!b) return;
  const name = b.dataset.name;
  switch (b.dataset.md) {
    case "refresh": send("models_info"); break;
    case "unload": send("model_unload", { name }); break;
    case "rename":
      ask(L`Nome da mostrare per ${name} (vuoto = nome originale):`, { ok: tr("Rinomina"), input: mname(name) === name ? "" : mname(name), empty: true })
        .then((v) => { if (v !== null) renameModel(name, v); });
      break;
    case "delete":
      ask(L`Eliminare definitivamente ${name} dal PC?\nPer riaverlo andrà riscaricato.`, { ok: tr("Elimina"), danger: true }).then((y) => y && send("model_delete", { name }));
      break;
    case "pull":
      if (b.dataset.fit === "no") ask(L`${name} è più grande della memoria di questo PC: probabilmente non partirà o sarà lentissimo. Scaricarlo lo stesso?`, { ok: tr("Scarica") }).then((y) => y && startPull(name));
      else startPull(name);
      break;
    case "variants": {
      const r = msearch.results[+b.dataset.i], key = r.source + ":" + r.name;
      msearch.open[key] = !msearch.open[key];
      if (msearch.open[key] && !msearch.variants[key]) send("model_variants", { name: r.name, source: r.source });
      renderModelResults();
      break;
    }
    case "morere": modelSearch(msearch.page + 1); break;
    case "pullstop": stopPull(name); break;
    case "check": send("engine_check"); toast(tr("Controllo l'ultima versione di Ollama…")); break;
    case "jobstop": send("engine_job_stop"); break;
    case "standalone":
      ask(tr("Rendere Studiolo indipendente da Alpaca?\n\n• Il motore Ollama viene copiato in ~/.local/share/studiolo/ollama (istantaneo, non occupa spazio in più).\n• I modelli vengono spostati in ~/.local/share/studiolo/models e al loro posto resta un collegamento, così Alpaca continua a vederli.\n\nDopo potrai disinstallare Alpaca senza perdere i modelli."), { ok: tr("Procedi") }).then((y) => y && send("engine_standalone"));
      break;
  }
});
/* Nome scelto dall'utente per un modello: si vede nella barra della chat, ma si usa sempre quello vero. */
function mname(n) {
  return (state.settings?.model_names || {})[n] || n;
}
function renameModel(name, alias) {
  const names = { ...(state.settings.model_names || {}) };
  alias = (alias || "").trim();
  if (alias && alias !== name) names[name] = alias; else delete names[name];
  state.settings.model_names = names;
  send("save_settings", { settings: { model_names: names }, quiet: true });
  send("models"); renderModelsDlg();
  if (state.chat && $("#artifact").hidden && !state.streaming) renderChat();     // aggiorna il nome sotto le risposte
}
function startPull(name) {
  name = (name || "").trim();
  if (!name) return;
  pulling[name] = { status: tr("inizio…"), done: 0, total: 0 };
  renderPulls();
  send("model_pull", { name });
}
$("#md-pull-btn").addEventListener("click", () => { startPull($("#md-pull-name").value); $("#md-pull-name").value = ""; });
$("#md-pull-name").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("#md-pull-btn").click(); } });

/* ---------- 📖 Guida: istruzioni ed esempi (contenuto in guide.js) ---------- */
function renderGuide(filter = "") {
  const q = filter.trim().toLowerCase();
  const items = GUIDE_L.filter((g) => !q || (g.title + g.text + g.ex.map((e) => e.p).join(" ")).toLowerCase().includes(q));
  $("#guide-toc").innerHTML = items.map((g) => `<a href="#g-${g.id}" data-gid="${g.id}"><span>${g.icon}</span>${esc(g.title)}</a>`).join("");
  $("#guide-content").innerHTML = items.map((g) => `<article id="g-${g.id}" class="md"><h3>${g.icon} ${esc(g.title)}</h3>${renderMarkdown(g.text.trim())}` +
    (g.ex.length ? L`<div class="g-ex"><div class="g-ex-title">Esempi da provare</div>` + g.ex.map((e, i) =>
      L`<button class="g-try" data-gid="${g.id}" data-i="${i}"><span class="g-p">${esc(e.p)}</span><span class="g-go">Prova ➤</span></button>`).join("") + `</div>` : "") +
    `</article>`).join("") || L`<p class="muted">Niente nella guida per «${esc(filter)}».</p>`;
}
function openGuide() {
  renderGuide($("#guide-search").value);
  $("#guide").hidden = false;
  $("#guide-search").focus({ preventScroll: true });
}
function closeGuide() { $("#guide").hidden = true; }
$("#open-guide").addEventListener("click", () => ($("#guide").hidden ? openGuide() : closeGuide()));
$("#guide-close").addEventListener("click", closeGuide);
$("#guide-search").addEventListener("input", (e) => renderGuide(e.target.value));
$("#guide-toc").addEventListener("click", (e) => {
  const a = e.target.closest("[data-gid]");
  if (!a) return;
  e.preventDefault();
  document.getElementById("g-" + a.dataset.gid)?.scrollIntoView({ behavior: "smooth", block: "start" });
});
$("#guide-content").addEventListener("click", (e) => {
  const b = e.target.closest(".g-try");
  if (!b) return;
  const ex = GUIDE_L.find((g) => g.id === b.dataset.gid).ex[+b.dataset.i];
  // apre una chat nuova con gli interruttori e l'agente giusti, e mette l'esempio nella casella (lo invii tu)
  if (state.chat?.messages.length) newChat();
  if (ex.agent && allAgents()[ex.agent]) { $("#mode-select").value = ex.agent; $("#mode-select").dispatchEvent(new Event("change")); }
  for (const id of ex.on || []) {
    const t = document.getElementById(id);
    if (t && !t.checked && !t.disabled) { t.checked = true; t.dispatchEvent(new Event("change")); }
  }
  closeGuide();
  const input = $("#input");
  input.value = ex.p;
  input.dispatchEvent(new Event("input"));
  input.focus();
  toast(tr("Esempio pronto: premi Invio per mandarlo"));
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#guide").hidden) { e.preventDefault(); e.stopPropagation(); closeGuide(); }
}, true);

/* ---------- modalità agente: gemma lavora sui file di una cartella ---------- */
const FS_LABEL = {
  list_files: [tr("Elenco file"), "📁"], read_file: [tr("Letto"), "📄"], search_files: [tr("Cercato nei file"), "🔎"],
  write_file: [tr("Scritto"), "📝"], edit_file: [tr("Modificato"), "✏️"], run_command: [tr("Comando"), "⌨️"],
  scan_papers: [tr("Articoli esaminati"), "📚"], move_files: [tr("Spostati o rinominati"), "🗂"],
};
const agentOn = () => $("#agent-toggle").checked && !!state.chat?.workdir;
const shortPath = (p) => (p || "").replace(/^\/home\/[^/]+/, "~");
function diffHtml(text) {
  return esc(text || "").split("\n").map((l) =>
    /^(\+\+\+|---)/.test(l) ? `<span class="d-file">${l}</span>` : l.startsWith("@@") ? `<span class="d-hunk">${l}</span>`
      : l.startsWith("+") ? `<span class="d-add">${l}</span>` : l.startsWith("-") ? `<span class="d-del">${l}</span>` : l).join("\n");
}
const mcpKey = (st) => `${st.server}_${st.code_src}`.replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 64);
function mcpStepHtml(st) {
  const running = st.code === undefined;
  const status = st.denied ? tr("rifiutato") : running ? (st.approve ? tr("aspetta la tua conferma…") : "…")
    : st.error ? tr("errore:") + " " + esc(st.error) : st.code === 0 ? "✓" : "✗";
  const args = st.args && st.args !== "{}" ? `<pre class="tool-out">${esc(st.args)}</pre>` : "";
  const out = st.output ? `<pre class="tool-out">${esc(st.output)}</pre>` : "";
  return `<div class="tool-step fs-step${st.denied ? " off" : ""}"><details><summary>🔌 <b>${esc(st.server || "")}</b> · ${esc(st.code_src || "")} <span class="muted">${status}</span></summary>${args}${out}</details></div>`;
}
function fsStepHtml(st, idx) {
  const [label, icon] = FS_LABEL[st.fs] || [st.fs, "🛠"];
  const running = st.code === undefined;
  const status = st.denied ? "rifiutato" : st.undone ? "annullato" : running ? (st.approve ? tr("aspetta la tua conferma…") : "…")
    : st.error ? tr("errore:") + " " + esc(st.error) : st.fs === "run_command" ? (st.code === 0 ? "✓" : L`✗ codice ${st.code}`) : "✓";
  const isEdit = st.fs === "write_file" || st.fs === "edit_file" || st.fs === "move_files";
  let body = "";
  if (st.fs === "run_command") {
    body = `<pre><code class="hljs">${hljs.highlight(st.code_src || "", { language: "bash", ignoreIllegals: true }).value}</code></pre>` +
      (st.output ? `<pre class="tool-out">${esc(st.output)}</pre>` : "");
  } else if (st.fs === "move_files" && st.preview) {
    body = `<pre class="tool-out">${esc(st.preview)}</pre>`;
  } else if (isEdit && st.preview) {
    body = st.new_file ? `<pre class="tool-out">${esc(st.preview)}</pre>` : `<pre class="diff">${diffHtml(st.preview)}</pre>`;
  } else if (st.output) {
    body = `<pre class="tool-out">${esc(st.output)}</pre>`;
  }
  const undo = isEdit && !running && !st.error && !st.denied && !st.undone && st.before !== false && st.workdir && (st.fs !== "move_files" || st.moves)
    ? L`<button class="fs-undo" data-fsundo="${idx}" title="Rimetti il file com'era prima di questa modifica">↺ Annulla</button>` : "";
  const name = st.fs === "run_command" ? `<code>${esc((st.code_src || "").split("\n")[0].slice(0, 90))}</code>` : `<b>${esc(st.code_src)}</b>`;
  return `<div class="tool-step fs-step${st.denied || st.undone ? " off" : ""}"><details${running && st.fs === "run_command" ? " open" : ""}>` +
    `<summary>${icon} ${label} ${name} <span class="muted">${status}</span>${undo}</summary>${body}</details></div>`;
}
async function fsUndo(btn) {
  const msgEl = btn.closest(".msg");
  const m = state.chat?.messages[+msgEl?.dataset.index];
  if (!m) return;
  const st = m.steps[+btn.dataset.fsundo];
  if (!st || st.tool !== "fs") return;
  if (st.moves) {
    if (!(await ask(L`Rimettere i ${st.moves.length} file con i nomi e nelle cartelle di prima?`, { ok: tr("Annulla gli spostamenti") }))) return;
    send("agent_undo", { workdir: st.workdir, moves: st.moves });
    st.undone = true; saveChat(); fillMessage(msgEl, m, false);
    return;
  }
  const what = st.before === null ? L`eliminare ${st.path} (il file l'aveva creato il modello; va nel cestino)` : L`rimettere ${st.path} com'era prima di questa modifica`;
  if (!(await ask(L`Vuoi ${what}?\nLe modifiche fatte dopo a questo file andrebbero perse.`, { ok: tr("Annulla la modifica"), danger: true }))) return;
  send("agent_undo", { workdir: st.workdir, path: st.path, before: st.before });
  st.undone = true;
  saveChat();
  fillMessage(msgEl, m, false);
}
/* agganci per l'estensione di VS Code (vscode/extension.js) */
window.studioloWorkspace = (path) => {
  window.STUDIOLO_WORKSPACE = path || "";
  if (path && state.chat && !state.chat.messages.length && !state.chat.workdir) { state.chat.workdir = path; renderWorkdir(); }
};
window.studioloInsert = (text) => {
  const input = $("#input");
  input.value = (input.value.trim() ? input.value.replace(/\s*$/, "\n\n") : "") + text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
};
function pickWorkdir() { send("pick_folder", { start: state.chat?.workdir || state.settings.last_workdir || "" }); }
function setWorkdir(path) {
  if (!state.chat) newChat();
  state.chat.workdir = path;
  state.chat.autoApprove = {};
  state.settings.last_workdir = path;
  send("save_settings", { settings: { last_workdir: path }, quiet: true });
  if (state.chat.messages.length) saveChat();
  if (!$("#agent-toggle").checked) { $("#agent-toggle").checked = true; send("save_settings", { settings: { agent_tool: true }, quiet: true }); }
  renderWorkdir();
  toast(L`L'agente lavora in ${shortPath(path)}`);
}
function renderWorkdir() {
  const bar = $("#workdir-bar");
  if (!$("#agent-toggle").checked) { bar.hidden = true; return; }
  const wd = state.chat?.workdir;
  const auto = state.chat?.autoApprove || {};
  const perms = [auto.edit && "modifiche", auto.run && "comandi", auto.mcp && "strumenti esterni"].filter(Boolean);
  bar.innerHTML = `<span class="wd-ico">🤖</span>` + (wd
    ? L`<span>Agente nella cartella</span> <b title="${esc(wd)}">${esc(shortPath(wd))}</b>` +
      (perms.length ? L`<span class="muted">· consentiti senza chiedere: ${perms.join(" e ")}</span><button data-wd="reset" title="Torna a chiedere conferma ogni volta">chiedi sempre</button>` : "")
    : L`<span>Scegli la cartella su cui deve lavorare l'agente</span>`) +
    `<button data-wd="pick">📂 ${wd ? tr("Cambia") : tr("Scegli cartella")}</button>`;
  bar.hidden = false;
}
$("#workdir-bar").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.wd === "pick") pickWorkdir();
  if (b.dataset.wd === "reset" && state.chat) { state.chat.autoApprove = {}; saveChat(); renderWorkdir(); }
});
$("#agent-toggle").addEventListener("change", (e) => {
  send("save_settings", { settings: { agent_tool: e.target.checked }, quiet: true });
  if (e.target.checked && state.chat && !state.chat.workdir) {
    if (state.settings.last_workdir) state.chat.workdir = state.settings.last_workdir;
    else pickWorkdir();
  }
  renderWorkdir();
});

/* conferma prima di modificare file o lanciare comandi */
let approveState = null;
function showApprove(rid, step) {
  approveState = { rid, step };
  const box = $("#approve-panel");
  const run = step.approve === "run";
  const moves = step.fs === "move_files";
  if (step.approve === "mcp") {
    box.innerHTML = `<div class="ask-head"><span class="ask-title">🔌 ` + L`Il modello vuole usare lo strumento esterno <b>${esc(step.server)}</b> · <b>${esc(step.code_src)}</b>` + `</span></div>` +
      `<div class="ap-body"><pre class="tool-out">${esc(step.preview || "")}</pre></div>` +
      L`<div class="ap-actions"><button type="button" class="primary" data-ap="yes" title="Invio">Consenti</button>` +
      L`<button type="button" data-ap="always">Consenti sempre in questa chat (strumenti esterni)</button>` +
      L`<form class="ap-no"><input placeholder="Rifiuta e spiega cosa preferisci (facoltativo)…" autocomplete="off"><button type="submit" data-ap="no">Rifiuta</button></form></div>`;
    box.hidden = false;
    setTimeout(() => $("[data-ap=yes]", box).focus({ preventScroll: true }), 30);
    scrollBottom();
    return;
  }
  const title = run ? tr("Il modello vuole eseguire questo comando") : moves ? L`Il modello vuole spostare o rinominare ${step.code_src}` : step.new_file ? L`Il modello vuole creare <b>${esc(step.code_src)}</b>` : L`Il modello vuole modificare <b>${esc(step.code_src)}</b>`;
  const body = run ? `<pre><code class="hljs">${hljs.highlight(step.preview || "", { language: "bash", ignoreIllegals: true }).value}</code></pre>`
    : step.new_file || moves ? `<pre class="tool-out">${esc(step.preview || "")}</pre>` : `<pre class="diff">${diffHtml(step.preview)}</pre>`;
  box.innerHTML = `<div class="ask-head"><span class="ask-title">${run ? "⌨️" : "✏️"} ${title} <small class="muted">${tr("in")} ${esc(shortPath(state.chat?.workdir))}</small></span></div>` +
    `<div class="ap-body">${body}</div>` +
    L`<div class="ap-actions"><button type="button" class="primary" data-ap="yes" title="Invio">Consenti</button>` +
    L`<button type="button" data-ap="always">Consenti sempre in questa chat (${run ? tr("comandi") : tr("modifiche")})</button>` +
    L`<form class="ap-no"><input placeholder="Rifiuta e spiega cosa preferisci (facoltativo)…" autocomplete="off"><button type="submit" data-ap="no">Rifiuta</button></form></div>`;
  box.hidden = false;
  setTimeout(() => $("[data-ap=yes]", box).focus({ preventScroll: true }), 30);
  scrollBottom();
}
function hideApprove() { approveState = null; const b = $("#approve-panel"); b.hidden = true; b.innerHTML = ""; }
function answerApprove(choice, reason = "") {
  if (!approveState) return;
  if (choice === "always" && state.chat) {
    state.chat.autoApprove = { ...(state.chat.autoApprove || {}), [approveState.step.approve]: true };
    renderWorkdir();
  }
  send("agent_answer", { rid: approveState.rid, choice, reason });
  hideApprove();
}
$("#approve-panel").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-ap]");
  if (!b || b.type === "submit") return;
  answerApprove(b.dataset.ap);
});
$("#approve-panel").addEventListener("submit", (e) => {
  e.preventDefault();
  answerApprove("no", $(".ap-no input", e.currentTarget).value.trim());
});
document.addEventListener("keydown", (e) => {
  if (!approveState) return;
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); answerApprove("no"); }
}, true);

/* ---------- domande di gemma (ask_user): finestrella sopra la barra della chat ---------- */
let askState = null;  // { rid, step, chosen: Set }
/* testo semplice con le formule $...$ disegnate da KaTeX */
const mathText = (t) => String(t).split(/(\$[^$\n]+\$)/g).map((p) =>
  p.length > 2 && p.startsWith("$") && p.endsWith("$") ? renderMath(p.slice(1, -1), false) : esc(p)).join("");
function showAsk(rid, step) {
  const box = $("#ask-panel");
  askState = { rid, step, chosen: new Set() };
  const opts = (step.options || []).map((o, i) =>
    `<button type="button" class="ask-opt" data-i="${i}"><span class="n">${i + 1}</span><span class="t">${mathText(o)}</span></button>`).join("");
  box.innerHTML = `<div class="ask-head"><span class="ask-title">${mathText(step.code_src)}</span>` +
    L`<button type="button" class="ask-close" title="Chiudi senza rispondere (Esc)">✕</button></div>` +
    `<div class="ask-opts">${opts}</div>` +
    L`<form class="ask-other"><input placeholder="Altro… scrivi una risposta tua e premi Invio" autocomplete="off">` +
    (step.multiple ? L`<button type="button" class="primary ask-confirm">Conferma</button>` : "") + `</form>` +
    (step.multiple ? L`<div class="ask-hint muted">Puoi sceglierne più di una</div>` : L`<div class="ask-hint muted">Tasti 1–${(step.options || []).length} per scegliere</div>`);
  box.hidden = false;
  setTimeout(() => $("input", box).focus({ preventScroll: true }), 30);
  scrollBottom();
}
function hideAsk() { askState = null; conv.asking = false; const b = $("#ask-panel"); b.hidden = true; b.innerHTML = ""; }
function answerAsk(text) {
  if (!askState) return;
  send("ask_answer", { rid: askState.rid, answer: text });
  if (conv.on) { send("conv_pause"); setConvLabel("pensa"); }   // risposta data: il microfono aspetta la fine della risposta
  hideAsk();
}
$("#ask-panel").addEventListener("click", (e) => {
  if (!askState) return;
  const opt = e.target.closest(".ask-opt");
  if (opt) {
    const label = askState.step.options[+opt.dataset.i];
    if (!askState.step.multiple) return answerAsk(label);
    opt.classList.toggle("on");
    askState.chosen.has(label) ? askState.chosen.delete(label) : askState.chosen.add(label);
    return;
  }
  if (e.target.closest(".ask-close")) return answerAsk("(L'utente ha chiuso la domanda senza rispondere: procedi con la scelta più ragionevole e dillo.)");
  if (e.target.closest(".ask-confirm")) {
    const other = $(".ask-other input", e.currentTarget).value.trim();
    const all = [...askState.chosen, ...(other ? [other] : [])];
    if (all.length) answerAsk(all.join("; "));
  }
});
$("#ask-panel").addEventListener("submit", (e) => {
  e.preventDefault();
  if (!askState) return;
  const v = $(".ask-other input", e.currentTarget).value.trim();
  const all = askState.step.multiple ? [...askState.chosen, ...(v ? [v] : [])] : (v ? [v] : []);
  if (all.length) answerAsk(all.join("; "));
});
document.addEventListener("keydown", (e) => {
  if (!askState) return;
  if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); $(".ask-close").click(); return; }
  const t = e.target;
  const typing = (t.tagName === "INPUT" || t.tagName === "TEXTAREA") && (!t.closest("#ask-panel") || t.value);
  if (!typing && /^[1-9]$/.test(e.key) && !e.ctrlKey && !e.altKey) {
    const b = $(`.ask-opt[data-i="${+e.key - 1}"]`);
    if (b) { e.preventDefault(); b.click(); }
  }
}, true);

function imagesOn() { const t = $("#images-toggle"); return t.checked && !t.disabled; }
let searchTimer;
$("#chat-search").addEventListener("input", () => {
  clearTimeout(searchTimer);
  const q = $("#chat-search").value.trim();
  if (q.length < 2) return renderChatList();
  searchTimer = setTimeout(() => send("search_chats", { q }), 200);
});

function renderSearchResults(results) {
  const list = $("#chat-list");
  list.innerHTML = results.length ? "" : L`<div class="muted" style="padding:8px">Nessuna chat contiene questo testo</div>`;
  for (const c of results) {
    const it = document.createElement("div");
    it.className = "chat-item result" + (state.chat?.id === c.id ? " active" : "");
    it.innerHTML = `<div><span>${esc(c.title || tr("Chat"))}</span><small>${esc(c.snippet)}</small></div>`;
    it.addEventListener("click", () => {
      send("load_chat", { id: c.id });
    });
    list.appendChild(it);
  }
}

/* lettura ad alta voce */
let speaking = null;
function plainText(el) {
  const c = el.cloneNode(true);
  c.querySelectorAll(".codeblock, .tool-step, details, .katex-mathml, .run-out").forEach((x) => x.remove());
  c.querySelectorAll(".katex").forEach((x) => x.replaceWith(" formula "));
  return c.innerText.replace(/\s+/g, " ").trim();
}
function refreshMeta(m) {
  const i = state.chat?.messages.indexOf(m);
  const el = i >= 0 ? messagesEl.querySelector(`.msg[data-index="${i}"]`) : null;
  const b = el?.querySelector('[data-mact="speak"]');
  if (b) b.textContent = speaking === m ? tr("■ Ferma") : tr("🔊 Leggi");
}
function speak(m, el) {
  if (speaking === m) { send("speak_stop"); speaking = null; refreshMeta(m); return; }
  const old = speaking;
  speaking = m;
  if (old) refreshMeta(old);
  send("speak", { text: plainText($(".bubble", el)) });
  refreshMeta(m);
}

/* memoria permanente (Impostazioni) */
function renderMemories() {
  const box = $("#mem-list");
  if (!box) return;
  box.innerHTML = state.memories.length ? "" : L`<div class="muted">Nessun ricordo. Scrivi in chat "ricorda che…" oppure aggiungilo qui.</div>`;
  for (const m of state.memories) {
    const row = document.createElement("div");
    row.className = "mem";
    row.innerHTML = L`<span>${esc(m.text)}</span><button type="button" title="Dimentica">✕</button>`;
    $("button", row).onclick = () => send("delete_memory", { id: m.id });
    box.appendChild(row);
  }
}
$("#mem-add").addEventListener("click", () => {
  const v = $("#mem-input").value.trim();
  if (v) { send("add_memory", { text: v }); $("#mem-input").value = ""; }
});
/* finestra stretta (come in Claude): l'elenco delle chat sparisce da solo e ☰ lo apre sopra la chat; si richiude
   scegliendo una chat o cliccando fuori. Finestra larga: ☰ lo mostra o nasconde come prima */
const NARROW = matchMedia("(max-width: 760px)");
$("#toggle-sidebar").addEventListener("click", (e) => {
  e.stopPropagation();
  if (NARROW.matches) document.body.classList.toggle("side-open");
  else document.body.classList.toggle("no-sidebar");
});
NARROW.addEventListener("change", () => document.body.classList.remove("side-open"));
document.addEventListener("click", (e) => {
  if (!document.body.classList.contains("side-open") || !NARROW.matches) return;
  const side = $("#sidebar");
  if (!side.contains(e.target) || e.target.closest(".chat-item, #new-chat, #open-settings, #open-guide")) document.body.classList.remove("side-open");
});
$("#model-select").addEventListener("change", (e) => {
  if (e.target.value === "__models") { e.target.value = state.chat?.model || state.settings.model; openModels(); return; }
  if (state.chat) state.chat.model = e.target.value;
  state.settings.model = e.target.value;
  send("save_settings", { settings: { model: e.target.value } });
});

/* la finestra non deve mai scorrere tutta insieme (scorrono solo chat e barra laterale):
   se succede (focus, scrollIntoView, ridimensionamento) si torna subito in cima */
addEventListener("scroll", () => { if (scrollX || scrollY) scrollTo(0, 0); });
document.body.addEventListener("scroll", () => { if (document.body.scrollTop) document.body.scrollTop = 0; });

/* Zoom come in un'app: Ctrl + rotellina, Ctrl + +/−, pizzico sul touchpad ingrandiscono solo la chat;
   barra laterale e barra in alto restano uguali. Ctrl + 0 torna al 100%. Il livello resta salvato. */
let zoomSaveT = null, pinchBase = 1;
function setChatZoom(z, save = true, show = true) {
  z = Math.min(2.5, Math.max(0.6, Math.round(z * 100) / 100));
  if (z !== chatZoom() || !messagesEl.style.zoom) {
    // il punto della chat che stai leggendo resta al suo posto
    const room = messagesEl.scrollHeight - messagesEl.clientHeight;
    const ratio = room > 0 ? messagesEl.scrollTop / room : 1;
    messagesEl.style.zoom = z;
    messagesEl.scrollTop = ratio * (messagesEl.scrollHeight - messagesEl.clientHeight);
    if (state.settings) state.settings.chat_zoom = z;
    if (show) toast(L`Testo della chat: ${Math.round(z * 100)}%`, 1200);
  }
  if (save) {
    clearTimeout(zoomSaveT);
    zoomSaveT = setTimeout(() => send("save_settings", { settings: { chat_zoom: z }, quiet: true }), 500);
  }
}
const chatZoom = () => parseFloat(messagesEl.style.zoom) || 1;
addEventListener("wheel", (e) => {
  if (!e.ctrlKey) return;
  e.preventDefault();  // niente zoom di tutta la pagina
  setChatZoom(chatZoom() * (e.deltaY < 0 ? 1.1 : 1 / 1.1));
}, { passive: false, capture: true });
addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  if (e.key === "+" || e.key === "=" || e.code === "NumpadAdd") setChatZoom(chatZoom() * 1.1);
  else if (e.key === "-" || e.code === "NumpadSubtract") setChatZoom(chatZoom() / 1.1);
  else if (e.key === "0" || e.code === "Numpad0") setChatZoom(1);
  else return;
  e.preventDefault(); e.stopPropagation();
}, true);
// pizzico sul touchpad: lo intercetta la finestra (studiolo.py) e lo manda qui
window.pinchZoom = (phase, scale) => {
  if (phase === "begin") pinchBase = chatZoom();
  else setChatZoom(pinchBase * scale, phase === "end", true);
};

/* impostazioni */
/* Impostazioni → Strumenti: i valori di ogni strumento, già scritti (mai caselle vuote) e con ↺ per tornare al
   predefinito. I predefiniti e i limiti arrivano dal programma (TOOL_OPTS in studiolo.py) */
const TOOL_OPT_UI = [
  ["🐍 Python", [["python", "Interprete Python per ▶", "text"], ["run_timeout", "Tempo massimo per eseguire il codice (secondi)"],
    ["tool_rounds", "Strumenti usati al massimo in una risposta"]]],
  ["📚 Appunti", [["notes_k", "Brani degli appunti trovati per ogni ricerca"]]],
  ["🎨 Immagini", [["image_steps", "Passi di generazione di un'immagine (più passi = più lento)"]]],
  ["🌐 Internet", [["web_k", "Risultati per ogni ricerca"], ["web_page_chars", "Testo letto da ogni pagina (caratteri)"]]],
  ["🔬 Ricerca approfondita", [["research_queries", "Ricerche al massimo"], ["research_pages", "Pagine lette al massimo"]]],
  ["📋 Piano", [["plan_steps", "Passi al massimo"]]],
  ["🤖 Agente", [["agent_rounds", "Passaggi al massimo sui file"]]],
  ["💬 Risposte", [["max_tokens", "Lunghezza massima di una risposta, ragionamento compreso (token; anche per ogni passo di Piano e Agente)"]]],
  ["🔧 Anteprima", [["autofix_max", "Correzioni automatiche di fila"]]],
];
function toolOptDefault(k) { return (state.defaults || {})[k]; }
function renderToolOpts() {
  const box = $("#tool-opts");
  box.innerHTML = TOOL_OPT_UI.map(([group, opts]) => `<div class="topt-group"><div class="topt-head">${esc(tr(group))}</div>` +
    opts.map(([k, label, type]) => {
      const [lo, hi] = (state.limits || {})[k] || [];
      const d = toolOptDefault(k);
      const v = state.settings[k] === undefined || state.settings[k] === null || state.settings[k] === "" ? d : state.settings[k];
      const input = type === "text" ? `<input data-topt="${k}" value="${esc(String(v ?? ""))}">`
        : `<input data-topt="${k}" type="number" value="${esc(String(v ?? ""))}"${lo !== undefined ? ` min="${lo}" max="${hi}"` : ""}>`;
      return `<label class="topt-row"><span>${esc(tr(label))}</span>${input}` +
        `<button type="button" class="topt-reset" data-treset="${k}" title="${esc(L`Torna al predefinito: ${d}`)}">↺</button></label>`;
    }).join("") + `</div>`).join("");
  box.querySelectorAll("[data-topt]").forEach(markToolOpt);
}
function markToolOpt(inp) {
  const d = toolOptDefault(inp.dataset.topt);
  const same = String(inp.value).trim() === String(d ?? "");
  inp.closest(".topt-row").classList.toggle("changed", !same);
}
$("#tool-opts").addEventListener("input", (e) => { if (e.target.dataset.topt) markToolOpt(e.target); });
$("#tool-opts").addEventListener("click", (e) => {
  const k = e.target.dataset?.treset;
  if (!k) return;
  e.preventDefault();
  const inp = $(`[data-topt="${k}"]`);
  inp.value = toolOptDefault(k) ?? "";
  markToolOpt(inp);
});
function readToolOpts(s) {
  for (const inp of document.querySelectorAll("[data-topt]")) {
    const k = inp.dataset.topt, d = toolOptDefault(k), v = inp.value.trim();
    if (inp.type !== "number") { s[k] = v && v !== String(d ?? "") ? v : (k === "python" ? d ?? "" : ""); continue; }
    const [lo, hi] = (state.limits || {})[k] || [-Infinity, Infinity];
    const n = Math.round(Number(v));
    s[k] = !v || !Number.isFinite(n) || n === d ? null : Math.max(lo, Math.min(hi, n));   // null = predefinito
  }
}
const FIELDS = ["system_prompt:s-system", "temperature:s-temperature", "num_ctx:s-num_ctx", "keep_alive:s-keep_alive",
  "host:s-host", "web_key:s-web_key", "dictation_lang:s-dictation_lang",
  "tts_rate:s-tts_rate", "tts_pitch:s-tts_pitch", "tts_variant:s-tts_variant", "tts_engine:s-tts_engine",
  "piper_voice:s-piper_voice", "ui_lang:s-ui_lang", "openai_url:s-openai_url", "openai_key:s-openai_key", "mcp:s-mcp"].map((p) => p.split(":"));
// motori: indirizzi predefiniti dei server compatibili con OpenAI (uguali a backend.PRESETS)
const ENGINE_URLS = { lmstudio: "http://127.0.0.1:1234/v1", llamacpp: "http://127.0.0.1:8080/v1", jan: "http://127.0.0.1:1337/v1",
  vllm: "http://127.0.0.1:8000/v1" };
function engineChoice(s) {
  if ((s.backend || "ollama") === "ollama") return "ollama";
  const url = String(s.openai_url || "").replace(/[/]+$/, "");
  return Object.keys(ENGINE_URLS).find((k) => ENGINE_URLS[k] === url) || "custom";
}
function engineFields() {
  const v = $("#s-engine").value;
  document.querySelectorAll(".openai-only").forEach((el) => { el.hidden = v === "ollama"; });
  if (ENGINE_URLS[v]) $("#s-openai_url").value = ENGINE_URLS[v];
}
$("#s-engine").addEventListener("change", engineFields);
$("#open-settings").addEventListener("click", () => {
  const ka = $("#s-keep_alive"), kv = String(state.settings.keep_alive ?? "5m");
  if (![...ka.options].some((o) => o.value === kv)) ka.add(new Option(kv, kv));   // un valore scritto a mano resta
  for (const [k, id] of FIELDS) document.getElementById(id).value = state.settings[k] ?? "";
  if (!ka.value) ka.value = "5m";
  $("#s-notes").value = (state.settings.notes_folders || []).join("\n");
  renderToolOpts();
  $("#s-preview_autofix").checked = state.settings.preview_autofix !== false;
  $("#s-update_check").checked = state.settings.update_check !== false;
  $("#s-pylibs").textContent = tr("Controllo le librerie…"); send("pylibs_info");
  $("#s-engine").value = engineChoice(state.settings);
  document.querySelectorAll(".openai-only").forEach((el) => { el.hidden = $("#s-engine").value === "ollama"; });
  $("#s-system").placeholder = DEFAULT_SYSTEM;
  send("voices_info");
  ttsLabels();
  $("#s-search").value = ""; setSearch(""); setTab(state.setTab || "general");
  $("#settings").showModal();
});
/* schede e ricerca nelle Impostazioni */
function setTab(name) {
  state.setTab = name;
  document.querySelectorAll("#set-tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  document.querySelectorAll("#settings .set-pane").forEach((p) => p.classList.toggle("on", p.dataset.pane === name));
  $(".set-panes").scrollTop = 0;
}
$("#set-tabs").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-tab]");
  if (!b) return;
  if ($("#s-search").value) { $("#s-search").value = ""; setSearch(""); }
  setTab(b.dataset.tab);
});
function setSearch(q) {
  const dlg = $("#settings");
  q = q.trim().toLowerCase();
  dlg.classList.toggle("searching", !!q);
  document.querySelectorAll("#set-tabs button").forEach((b) => b.classList.toggle("on", !q && b.dataset.tab === (state.setTab || "general")));
  let any = false;
  for (const pane of document.querySelectorAll("#settings .set-pane")) {
    let hits = 0;
    for (const it of pane.querySelectorAll(".set-item")) {
      // il testo visibile e anche le voci dei menu a tendina (es. «Piper», «LM Studio»)
      const vis = it.cloneNode(true);
      vis.querySelectorAll("[hidden]").forEach((h) => h.remove());   // non le parti nascoste (es. la chiave dei server OpenAI)
      const text = (vis.textContent + " " + [...it.querySelectorAll("input[placeholder]")].map((i) => i.placeholder).join(" ")).toLowerCase();
      const hit = !q || text.includes(q);
      it.hidden = !hit;
      if (hit) hits++;
    }
    pane.classList.toggle("empty", !!q && !hits);
    for (const d of pane.querySelectorAll(".set-adv")) {
      if (q) { d.dataset.was ??= d.open ? "1" : ""; d.open = [...d.querySelectorAll(".set-item")].some((i) => !i.hidden); d.hidden = !d.open; }
      else { if (d.dataset.was !== undefined) { d.open = !!d.dataset.was; delete d.dataset.was; } d.hidden = false; }
    }
    if (hits) any = true;
  }
  $("#set-none").hidden = !q || any;
  $(".set-panes").scrollTop = 0;
}
$("#s-search").addEventListener("input", (e) => setSearch(e.target.value));
$("#s-search").addEventListener("keydown", (e) => {
  if (e.key === "Enter") e.preventDefault();                 // Invio non salva né chiude
  if (e.key === "Escape" && e.target.value) { e.preventDefault(); e.stopPropagation(); e.target.value = ""; setSearch(""); }
});
// librerie Python per calcoli, dati e documenti: si installano dall'app (Impostazioni, o quando ne manca una)
const PYLIBS_MODS = ["numpy", "scipy", "sympy", "matplotlib", "pandas", "openpyxl", "odf", "docx", "pptx", "pypdf"];
let pylibsAsked = false;
function installPylibs() { if ($("#settings").open) $("#settings").close(); openModels(); send("pylibs_install"); }
function offerPylibs(output) {
  const m = /No module named '([\w.]+)'/.exec(output || "");
  if (!m || !PYLIBS_MODS.includes(m[1].split(".")[0]) || pylibsAsked) return;
  pylibsAsked = true;
  ask(L`Al codice manca la libreria «${m[1]}». Installo le librerie per calcoli, dati e documenti (numpy, scipy, sympy, pandas, Excel, Word, PowerPoint)? Servono qualche minuto e circa 300 MB.`,
    { ok: tr("Installa") }).then((y) => y && installPylibs());
}
// 🔌 strumenti esterni (MCP): stesso formato degli altri assistenti; Prova avvia i server ed elenca gli strumenti
function mcpConfigError(text) {
  if (!text.trim()) return "";
  let d;
  try { d = JSON.parse(text); } catch (err) { return tr("JSON non valido: ") + err.message; }
  const servers = d && typeof d === "object" && !Array.isArray(d) ? d.mcpServers || d : null;
  if (!servers) return tr("Serve un oggetto JSON come {\"mcpServers\": {…}}");
  const bad = Object.entries(servers).find(([, c]) => !c || typeof c !== "object" || !(c.command || c.url));
  return bad ? L`«${bad[0]}»: serve «command» (programma da avviare) o «url»` : "";
}
$("#mcp-test").addEventListener("click", () => {
  const err = mcpConfigError($("#s-mcp").value);
  if (err || !$("#s-mcp").value.trim()) { $("#mcp-status").textContent = err || tr("Scrivi prima la configurazione"); return; }
  $("#mcp-status").textContent = tr("Avvio i server…");
  send("mcp_test", { text: $("#s-mcp").value });
});
function mcpTestResult(msg) {
  if (msg.error) { $("#mcp-status").textContent = msg.error; return; }
  $("#mcp-status").innerHTML = Object.entries(msg.servers).map(([name, r]) => r.error
    ? `✗ <b>${esc(name)}</b>: ${esc(r.error)}`
    : `✓ <b>${esc(name)}</b>: ` + L`${r.tools.length} strumenti` + ` <small>(${r.tools.map((t) => esc(t.name)).join(", ")})</small>`).join("<br>");
}
$("#s-pylibs").addEventListener("click", (e) => { if (e.target.closest("[data-pylibs]")) installPylibs(); });
$("#s-open-models").addEventListener("click", () => { $("#settings").close(); openModels(); });
$("#s-open-data").addEventListener("click", () => { $("#settings").close(); openData(); });
/* Aggiornamenti: riquadro in basso a destra; ✕ lo chiude (ricompare alla prossima apertura) */
function showUpdate(msg) {
  const pop = $("#update-pop");
  $("#up-bar").hidden = true; $("#up-go").disabled = false; $("#up-x").disabled = false;
  if (msg.error) { toast(tr("Controllo aggiornamenti non riuscito: ") + msg.error, 6000); return; }
  if (!msg.info) { toast(L`Studiolo è aggiornato (versione ${msg.current}).`, 4000); return; }
  const i = msg.info;
  state.updateInfo = i;
  $("#up-title").textContent = L`Studiolo ${i.version} è disponibile`;
  $("#up-text").textContent = (L`Hai la ${msg.current}.` + " ") + (i.method ? (i.size ? L`Si scarica (${mbs(i.size)}), poi Studiolo si chiude e si riapre aggiornato. Le chat restano.` : tr("Studiolo si aggiorna, si chiude e si riapre. Le chat restano."))
    : tr("Questa copia non si aggiorna da sola: scarica la nuova versione dalla pagina della release."));
  $("#up-notes").href = i.url || SHARE_URL + "/releases";
  $("#up-go").textContent = i.method ? tr("Aggiorna") : tr("Apri la pagina");
  pop.hidden = false;
}
$("#up-x").addEventListener("click", () => {
  if (state.updating) { send("update_stop"); return; }
  $("#update-pop").hidden = true;
});
$("#up-go").addEventListener("click", () => {
  const i = state.updateInfo;
  if (!i) return;
  if (!i.method) { send("open_link", { uri: i.url }); $("#update-pop").hidden = true; return; }
  state.updating = true;
  $("#up-go").disabled = true; $("#up-x").title = tr("Annulla");
  $("#up-bar").hidden = false; $("#up-bar > div").style.width = "0%";
  $("#up-text").textContent = i.method === "git" ? tr("Aggiorno il codice con git…") : tr("Scarico l'aggiornamento…");
  send("update_start");
});
$("#up-notes").addEventListener("click", (e) => { e.preventDefault(); send("open_link", { uri: e.currentTarget.href }); });
$("#s-update-now").addEventListener("click", () => send("update_check", { manual: true }));
function updateProgress(msg) {
  const end = () => { state.updating = false; $("#up-go").disabled = false; $("#up-x").title = tr("Chiudi"); $("#up-bar").hidden = true; };
  if (msg.cancelled) { end(); $("#up-text").textContent = tr("Aggiornamento annullato."); return; }
  if (msg.error) { end(); $("#up-text").textContent = tr("Non riuscito: ") + msg.error; return; }
  if (msg.ready) { $("#up-x").disabled = true; $("#up-bar > div").style.width = "100%"; $("#up-text").textContent = tr("Pronto: Studiolo si chiude e si riapre aggiornato…"); return; }
  if (msg.total) {
    $("#up-bar > div").style.width = Math.round((100 * msg.done) / msg.total) + "%";
    $("#up-text").textContent = L`Scarico l'aggiornamento… ${mbs(msg.done)} di ${mbs(msg.total)}`;
  }
}
/* Disinstalla: elenco di cosa c'è, con caselle per chat, modelli e motore; il resto va via con il programma */
$("#s-uninstall").addEventListener("click", () => {
  $("#settings").close();
  $("#un-items").innerHTML = L`<p class="muted">Guardo cosa c'è sul PC…</p>`;
  $("#un-total").textContent = ""; $("#un-progress").hidden = true; $("#un-go").disabled = true;
  $("#uninst-dlg").showModal();
  send("uninstall_info");
});
function renderUninstall(msg) {
  if (msg.error) { $("#un-items").textContent = tr("Non riuscito: ") + msg.error; return; }
  state.uninstall = msg.items;
  $("#un-items").innerHTML = msg.items.map((it) =>
    `<label class="un-item${it.fixed ? " fixed" : ""}"><input type="checkbox" data-un="${esc(it.key)}"${it.fixed || it.default ? " checked" : ""}${it.fixed ? " disabled" : ""}>` +
    `<span class="un-main"><b>${it.fixed ? "🔒 " : ""}${esc(tr(it.label))}</b><span class="muted small">${esc(it.key === "program" ? it.desc : tr(it.desc))}</span>` +
    (it.note ? `<span class="un-note small">${esc(tr(it.note))}</span>` : "") + `</span><span class="un-size">${mbs(it.size)}</span></label>`).join("");
  unTotal();
  $("#un-go").disabled = false;
}
function unKeys() { return [...document.querySelectorAll("#un-items [data-un]:checked")].map((c) => c.dataset.un); }
function unTotal() {
  const keys = unKeys(), items = state.uninstall || [];
  const gone = items.filter((i) => keys.includes(i.key)).reduce((t, i) => t + i.size, 0);
  const kept = items.filter((i) => !keys.includes(i.key));
  $("#un-total").innerHTML = L`Verranno cancellati <b>${mbs(gone)}</b>.` + (kept.length ? " " + L`Restano sul PC: ${esc(kept.map((i) => tr(i.label)).join(", "))}.` : "");
}
$("#un-items").addEventListener("change", () => {
  // con il programma se ne vanno anche le parti che stanno nella sua cartella (tranne i dati, messi al sicuro)
  const prog = $('#un-items [data-un="program"]');
  for (const it of state.uninstall || []) {
    if (!it.inside_program || it.key === "data" || it.fixed) continue;
    const c = $(`#un-items [data-un="${it.key}"]`);
    if (prog?.checked) { c.checked = true; c.disabled = true; } else c.disabled = false;
  }
  unTotal();
});
$("#un-go").addEventListener("click", () => {
  const keys = unKeys(), items = state.uninstall || [];
  const what = items.filter((i) => keys.includes(i.key)).map((i) => "• " + tr(i.label)).join("\n");
  ask(L`Cancellare definitivamente (non va nel cestino):` + "\n" + what + "\n" + tr("Studiolo poi si chiude."), { ok: tr("Disinstalla"), danger: true }).then((y) => {
    if (!y) return;
    $("#un-go").disabled = true; $("#un-cancel").disabled = true;
    document.querySelectorAll("#un-items input").forEach((c) => (c.disabled = true));
    $("#un-progress").hidden = false; $("#un-progress").textContent = tr("Inizio…");
    send("uninstall", { keys });
  });
});
/* crediti Tavily rimasti: numero accanto a 🌐 e riga sotto la chiave nelle Impostazioni */
function renderWebQuota() {
  const q = state.webQuota || {}, sw = $("#web-toggle").closest(".switch"), set = $("#web-quota-set");
  let badge = $("#web-quota");
  if (!badge) { badge = document.createElement("span"); badge.id = "web-quota"; sw.appendChild(badge); }
  const base = tr("Il modello può cercare su internet e leggere pagine web. Spento: tutto resta sul PC");
  if (!q.engine) { badge.hidden = true; set.hidden = true; sw.title = base; return; }
  let text;
  if (q.error) text = L`Tavily: non riesco a leggere i crediti (${q.error})`;
  else if (q.left == null) text = L`Tavily: ${q.used} ricerche fatte questo mese, senza limite`;
  else text = L`Tavily: ${q.left} ricerche rimaste su ${q.limit} questo mese`;
  set.textContent = text; set.hidden = false;
  sw.title = base + "\n" + text;
  badge.hidden = q.error || q.left == null;
  if (!badge.hidden) {
    badge.textContent = q.left;
    badge.className = q.left === 0 ? "out" : q.left < 0.1 * q.limit ? "low" : "";
  }
}
$("#s-web_key").addEventListener("change", () => send("web_quota", { key: $("#s-web_key").value, force: true }));
$("#web-toggle").addEventListener("change", () => $("#web-toggle").checked && send("web_quota"));
setTimeout(() => send("web_quota"), 2500);

/* ＋ Aggiungi a VS Code: costruisce l'estensione per questa copia di Studiolo e la installa nell'editor trovato */
$("#open-settings").addEventListener("click", () => { send("vscode_status"); send("web_quota"); });
$("#s-vscode").addEventListener("click", () => {
  $("#s-vscode").disabled = true;
  $("#vsc-status").textContent = tr("Installo l'estensione…");
  send("vscode_install", { editor: state.vscEditors?.[0] });
});
$("#s-vscode-rm").addEventListener("click", () => {
  ask(tr("Togliere l'estensione di Studiolo da VS Code? Le chat restano, e puoi rimetterla quando vuoi."), { ok: tr("Togli") }).then((y) => {
    if (!y) return;
    $("#s-vscode-rm").disabled = true;
    $("#vsc-status").textContent = tr("Tolgo l'estensione…");
    send("vscode_uninstall");
  });
});
function vscodeStatus(msg) {
  if (window.STUDIOLO_VSCODE) { $("#vsc-row").hidden = true; $("#uninst-row").hidden = true; return; }
  if (msg.kind === "vscode_uninstall") {
    $("#s-vscode-rm").disabled = false;
    toast(msg.ok ? (msg.editors.length ? L`Estensione tolta da ${msg.editors.join(", ")}. Se VS Code è aperto: «Developer: Reload Window».` : tr("L'estensione non era installata."))
      : tr("Non riuscito: ") + msg.error, 7000);
    return;
  }
  if (msg.installed) {
    $("#s-vscode-rm").hidden = !msg.installed.length;
    $("#s-vscode").textContent = msg.installed.length ? tr("↻ Aggiorna l'estensione") : tr("＋ Aggiungi a VS Code");
  }
  state.vscEditors = msg.editors;
  const st = $("#vsc-status"), b = $("#s-vscode");
  if (msg.kind === "vscode_install") {
    b.disabled = false;
    if (msg.ok) { st.innerHTML = L`Fatto: Studiolo è in ${esc(msg.editor)}. Aprilo con <b>Ctrl+Alt+J</b> o con «Studiolo» nella barra di stato (se era aperto: «Developer: Reload Window»).`; b.textContent = tr("↻ Aggiorna l'estensione"); }
    else st.textContent = tr("Non riuscito: ") + msg.error;
    return;
  }
  if (!msg.editors.length) { st.textContent = tr("VS Code non trovato su questo PC. Installalo da code.visualstudio.com, poi torna qui."); b.disabled = true; }
  else if (msg.installed?.length) { st.textContent = L`Installata in ${msg.installed.join(", ")}: si apre con Ctrl+Alt+J.`; b.disabled = false; }
  else { st.textContent = L`Trovato: ${msg.editors.join(", ")}. Un clic e Studiolo si apre dentro l'editor (Ctrl+Alt+J), con le stesse chat.`; b.disabled = false; }
}
/* ⤴ Condividi l'app: il link del progetto su GitHub (versioni pronte e istruzioni), niente archivi da preparare */
const SHARE_URL = "https://github.com/has2903/studiolo";
$("#s-share").addEventListener("click", () => send("open_link", { uri: SHARE_URL }));
$("#s-share-copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(SHARE_URL); }
  catch {
    const t = document.createElement("textarea"); t.value = SHARE_URL; document.body.appendChild(t); t.select();
    document.execCommand("copy"); t.remove();
  }
  toast(L`Link copiato: ${SHARE_URL}`);
});
$("#s-save").addEventListener("click", (e) => {
  const mcpErr = mcpConfigError($("#s-mcp").value);
  if (mcpErr) { e.preventDefault(); setTab("tools"); $("#s-mcp").closest("details").open = true; $("#mcp-status").textContent = mcpErr; $("#s-mcp").focus(); return; }
  const s = {};
  for (const [k, id] of FIELDS) {
    const v = document.getElementById(id).value;
    s[k] = ["temperature", "num_ctx", "run_timeout", "tts_rate", "tts_pitch"].includes(k) ? Number(v) : v;
  }
  readToolOpts(s);
  s.notes_folders = $("#s-notes").value.split("\n").map((x) => x.trim()).filter(Boolean);
  s.preview_autofix = $("#s-preview_autofix").checked;
  s.update_check = $("#s-update_check").checked;
  s.backend = $("#s-engine").value === "ollama" ? "ollama" : "openai";
  const reindex = JSON.stringify(s.notes_folders) !== JSON.stringify(state.settings.notes_folders || []);
  Object.assign(state.settings, s);
  send("save_settings", { settings: s });
  if (reindex) send("notes_reindex");
  if (s.ui_lang && s.ui_lang !== LANG) setTimeout(() => setLang(s.ui_lang), 300);
});

/* voce che legge: velocità, tono, timbro (si provano con ▶ Ascolta prima di salvare) */
function ttsLabels() {
  $("#o-tts_rate").textContent = $("#s-tts_rate").value + " " + tr("parole/min");
  const p = Number($("#s-tts_pitch").value);
  $("#o-tts_pitch").textContent = `${p} (${tr(p < 35 ? "grave" : p > 65 ? "acuto" : "medio")})`;
}
$("#s-tts_rate").addEventListener("input", ttsLabels);
/* voci Piper: elenco, stato, download */
const voices = { list: [], installed: [], available: false, dl: null };
function renderVoices(msg) {
  if (msg) Object.assign(voices, { list: msg.voices, installed: msg.installed, available: msg.available });
  const sel = $("#s-piper_voice");
  const want = sel.value || state.settings.piper_voice || "it_IT-paola-medium";
  sel.innerHTML = voices.list.map((v) => `<option value="${v.name}"${v.name === want ? " selected" : ""}>${esc(v.desc)}${voices.installed.includes(v.name) ? "" : tr(" (da scaricare)")}</option>`).join("");
  pipersStatus();
}
function pipersStatus() {
  const piper = $("#s-tts_engine").value === "piper";
  document.querySelectorAll("#settings .piper-only").forEach((e) => (e.hidden = !piper));
  document.querySelectorAll("#settings .espeak-only").forEach((e) => (e.hidden = piper));
  const name = $("#s-piper_voice").value, ok = voices.installed.includes(name);
  const st = $("#piper-status"), dl = $("#piper-dl");
  if (!voices.available) { st.textContent = tr("Ambiente della voce non installato (vedi README): uso espeak"); dl.hidden = true; return; }
  if (voices.dl?.name === name) { st.textContent = L`Scarico… ${voices.dl.pct}%`; dl.hidden = true; return; }
  st.textContent = ok ? tr("✓ voce installata") : tr("Questa voce va scaricata (circa 60 MB, una volta sola)");
  dl.hidden = ok;
}
$("#s-tts_engine").addEventListener("change", pipersStatus);
$("#s-piper_voice").addEventListener("change", pipersStatus);
$("#piper-dl").addEventListener("click", () => {
  voices.dl = { name: $("#s-piper_voice").value, pct: 0 };
  send("voice_download", { name: voices.dl.name });
  pipersStatus();
});
function voiceDownload(msg) {
  if (msg.finished) {
    voices.dl = null;
    toast(msg.error ? tr("Download della voce fallito: ") + msg.error : tr("Voce scaricata"), msg.error ? 6000 : 2500);
  } else voices.dl = { name: msg.name, pct: Math.round((100 * msg.done) / msg.total) };
  pipersStatus();
}
$("#s-tts_pitch").addEventListener("input", ttsLabels);
$("#tts-test").addEventListener("click", () => {
  if (speaking) { const old = speaking; speaking = null; refreshMeta(old); }
  const piper = $("#s-tts_engine").value === "piper";
  send("speak", { lang: "it", text: piper ? tr("Ciao! Questa è la voce che leggerà le risposte e con cui parleremo in conversazione.")
    : tr("Ciao! Questa è la voce che leggerà le risposte. Puoi cambiarne velocità, tono e timbro."),
    tts_rate: Number($("#s-tts_rate").value), tts_pitch: Number($("#s-tts_pitch").value), tts_variant: $("#s-tts_variant").value,
    tts_engine: $("#s-tts_engine").value, piper_voice: $("#s-piper_voice").value });
});
$("#tts-reset").addEventListener("click", () => {
  $("#s-tts_rate").value = 165; $("#s-tts_pitch").value = 50; $("#s-tts_variant").value = ""; ttsLabels();
});

document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "n") { e.preventDefault(); newChat(); }
  if (e.key === "Escape" && state.streaming) send("stop", { rid: state.streaming.rid });
});

/* ---------- 🎙 conversazione a voce a mani libere (voice.py) ---------- */
const VOICE_HINT = `
- Siete in conversazione A VOCE: l'utente parla al microfono e la tua risposta viene letta ad alta voce.
  Rispondi breve e parlato (2-5 frasi), niente elenchi, tabelle, codice, formule o emoji, a meno che l'utente non li chieda esplicitamente.
  Il testo dell'utente è una trascrizione automatica: se una parola sembra sbagliata, interpreta il senso.`;
const conv = { on: false, rid: null, said: 0, lang: "it", asking: false };
const CONV_LABEL = { ascolto: tr("Ti ascolto…"), parli: tr("Stai parlando…"), trascrivo: tr("Trascrivo…"), pensa: tr("Il modello pensa…"), parlo: tr("Il modello parla") };
// testo da leggere: senza blocchi di codice, formule, segni Markdown e passi degli strumenti
function speakable(raw, final) {
  let t = raw.replace(/KXTOOL\d+KX/g, " ");
  const fences = t.split("```");
  if (fences.length % 2 === 0 && !final) fences.pop(); // blocco di codice ancora aperto: si aspetta
  t = fences.filter((_, i) => i % 2 === 0).join(tr(" (codice nella chat) "));
  return t.replace(/\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]/g, " ")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/`/g, "").replace(/[*_#>|~]+/g, "").replace(/^\s*[-+]\s+/gm, "").replace(/[ \t]+/g, " ");
}
// manda a voce le frasi complete non ancora dette; final: anche l'ultimo pezzo. Ritorna true se ha mandato qualcosa
function convFeed(raw, final) {
  const t = speakable(raw, final);
  let rest = t.slice(conv.said);
  if (!final) {
    let cut = -1;
    for (const mm of rest.matchAll(/[.!?;:](?=\s)|\n/g)) cut = mm.index;
    if (cut < 25) return false;   // frasi troppo corte si uniscono alla successiva
    rest = rest.slice(0, cut + 1);
  }
  conv.said += rest.length;
  if (!rest.trim()) return false;
  send("conv_say", { text: rest.trim(), lang: conv.lang });
  return true;
}
function startConv() {
  if (conv.on) return endConv();
  if (state.streaming) return toast(tr("Aspetta che finisca la risposta"));
  conv.on = true;
  $("#conv-btn").classList.add("on");
  $("#conv-bar").hidden = false;
  setConvLabel("ascolto", tr("Preparo la voce…"));
  send("conv_start");
}
function endConv() {
  conv.on = false; conv.rid = null;
  $("#conv-btn").classList.remove("on");
  $("#conv-bar").hidden = true;
  send("conv_stop");
}
function setConvLabel(st, text) {
  $("#conv-bar").dataset.state = st;
  $("#conv-state").textContent = text || CONV_LABEL[st] || st;
}
function convState(msg) {
  if (msg.state === "errore") { toast(tr("Conversazione: ") + msg.error, 7000); if (conv.on) endConv(); return; }
  if (msg.state === "spento" || !conv.on) return;
  setConvLabel(msg.state);
}
// gemma fa una domanda con opzioni durante la conversazione: la legge ad alta voce e si risponde a voce
function convAsk(s, step) {
  if (!conv.on || conv.rid !== s.rid) return;
  convFeed(target(s).content.replace(/KXTOOL\d+KX\s*$/, ""), true);   // quello che aveva scritto prima della domanda
  const opts = step.options || [];
  const list = opts.map((o, i) => `${i + 1}: ${o}`).join(". ");
  send("conv_say", { text: speakable(step.code_src + (list ? ". " + list + "." : ""), true).trim(), lang: conv.lang });
  conv.asking = true;
}
const ORDINALS = [["1", "uno", "una", "prima", "primo", "first", "one"], ["2", "due", "seconda", "secondo", "second", "two"],
  ["3", "tre", "terza", "terzo", "third", "three"], ["4", "quattro", "quarta", "quarto", "fourth", "four"],
  ["5", "cinque", "quinta", "quinto", "fifth", "five"], ["6", "sei", "sesta", "sesto", "sixth", "six"]];
// "la seconda", "2", "opzione tre" → il testo di quell'opzione; altrimenti la frase detta così com'è
function spokenChoice(text, opts) {
  const words = text.toLowerCase().replace(/[^\p{L}\p{N} ]/gu, " ").split(/\s+/).filter(Boolean);
  if (opts?.length && words.length <= 4) {
    const k = ORDINALS.findIndex((alts) => words.some((w) => alts.includes(w)));
    if (k >= 0 && k < opts.length) return opts[k];
  }
  return text;
}
function convText(msg) {
  if (!conv.on) return;
  if (askState && state.streaming?.rid === askState.rid) {
    // risposta a voce alla domanda in corso: la risposta continua, non si ricomincia
    conv.asking = false;
    setConvLabel("pensa");
    return answerAsk(spokenChoice(msg.text, askState.step.options));
  }
  if (state.streaming) send("stop", { rid: state.streaming.rid });
  conv.lang = msg.lang === "en" ? "en" : "it";
  setConvLabel("pensa");
  const go = () => {
    if (state.streaming) return setTimeout(go, 100);
    sendMessage(msg.text);
    if (state.streaming) { conv.rid = state.streaming.rid; conv.said = 0; }
    else send("conv_listen");
  };
  go();
}
function convSaid() {
  if (!conv.on) return;
  if (conv.asking && askState) return send("conv_listen");   // domanda letta: ora si ascolta la risposta
  if (conv.rid && state.streaming?.rid === conv.rid) setConvLabel("pensa");
  else send("conv_listen");
}
function convBarge() {
  // hai parlato sopra gemma: si ferma subito, la tua frase diventa la prossima domanda
  if (askState) return setConvLabel("parli");   // stai rispondendo alla domanda mentre la legge: la risposta prosegue
  if (state.streaming && state.streaming.rid === conv.rid) send("stop", { rid: conv.rid });
  conv.rid = null;
  setConvLabel("parli");
}
$("#conv-btn").addEventListener("click", startConv);
$("#conv-end").addEventListener("click", endConv);
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.shiftKey && (e.key === "m" || e.key === "M")) { e.preventDefault(); e.stopPropagation(); startConv(); }
}, true);

/* dettatura */
const mic = { state: "idle", t0: 0, timer: null };
function setMic(st) {
  mic.state = st;
  const b = $("#mic");
  b.classList.toggle("recording", st === "recording");
  b.classList.toggle("busy", st === "transcribing");
  clearInterval(mic.timer);
  if (st === "recording") {
    mic.t0 = Date.now();
    const tick = () => { const s = Math.floor((Date.now() - mic.t0) / 1000); b.textContent = `● ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
    tick(); mic.timer = setInterval(tick, 500);
  } else b.innerHTML = st === "transcribing" ? ICON.dots : ICON.mic;
}
function toggleMic() {
  if (mic.state === "idle") { send("dictate_start"); setMic("starting"); }
  else if (mic.state === "recording") send("dictate_stop");
}
function onDictation(msg) {
  if (msg.recording) return setMic("recording");
  if (msg.transcribing) return setMic("transcribing");
  setMic("idle");
  if (msg.error) return toast(tr("Dettatura: ") + msg.error, 6000);
  if (msg.cancelled) return toast(tr("Dettatura annullata"));
  const text = (msg.text || "").trim();
  if (!text) return toast(tr("Non ho sentito niente"));
  const input = $("#input");
  const sep = input.value && !/\s$/.test(input.value) ? " " : "";
  input.value += sep + text;
  autoGrow();
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
}
$("#mic").addEventListener("click", toggleMic);
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && !e.shiftKey && (e.key === "m" || e.key === "M")) { e.preventDefault(); toggleMic(); }
  if (e.key === "Escape" && mic.state === "recording") { e.stopPropagation(); send("dictate_cancel"); }
}, true);

let toastTimer;
function toast(text, ms = 2200) {
  const t = $("#toast");
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), ms);
}

/* ---------- dentro VS Code (vscode/extension.js): come un assistente dell'editor ----------
   niente barra laterale con tutte le chat: in alto 🕘 elenca le chat della cartella aperta, ＋ ne apre una nuova */
function setupVSCode() {
  document.body.classList.add("vscode", "no-sidebar");
  $("#toggle-sidebar").hidden = true;
  const ico = (d) => `<svg class="i" viewBox="0 0 24 24">${d}</svg>`;
  const bar = document.createElement("div");
  bar.className = "vsc-bar";
  bar.innerHTML =
    L`<button id="vsc-history" class="icon-btn" title="Chat di questa cartella">` + ico('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>') + `</button>` +
    L`<button id="vsc-new" class="icon-btn" title="Nuova chat">` + ico('<path d="M12 5v14M5 12h14"/>') + `</button>`;
  $("header").prepend(bar);
  const tail = document.createElement("div");
  tail.className = "vsc-bar";
  tail.innerHTML = L`<button id="vsc-guide" class="icon-btn" title="Guida">📖</button>` +
    L`<button id="vsc-settings" class="icon-btn" title="Impostazioni">` +
    ico('<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>') + `</button>`;
  $("header").appendChild(tail);
  $("#vsc-new").addEventListener("click", () => { closeVscHistory(); newChat(); });
  $("#vsc-guide").addEventListener("click", () => $("#open-guide").click());
  $("#vsc-settings").addEventListener("click", () => $("#open-settings").click());
  $("#vsc-history").addEventListener("click", (e) => { e.stopPropagation(); $(".vsc-history") ? closeVscHistory() : openVscHistory(); });
  // titolo e chat della scheda: VS Code li mostra sulla scheda e la riapre sulla stessa chat
  new MutationObserver(() => window.studioloChatChanged?.(state.chat?.messages.length ? state.chat.id : "", state.chat?.title || ""))
    .observe($("#chat-title"), { childList: true, characterData: true, subtree: true });
}
const inFolder = (wd, root) => !!wd && (wd === root || wd.startsWith(root.replace(/\/$/, "") + "/"));
function vscChats(all) {
  const root = window.STUDIOLO_WORKSPACE || "";
  return state.chats.filter((c) => all || !root || inFolder(c.workdir, root));
}
function closeVscHistory() { $(".vsc-history")?.remove(); }
function openVscHistory() {
  closeVscHistory();
  const box = document.createElement("div");
  box.className = "vsc-history";
  const root = window.STUDIOLO_WORKSPACE || "";
  box.innerHTML = L`<input type="search" placeholder="Cerca nelle chat">` + `<div class="vsc-list"></div>` +
    (root ? L`<label class="vsc-all"><input type="checkbox"> anche le chat di altre cartelle</label>` : "");
  const list = $(".vsc-list", box), q = $("input[type=search]", box), all = $(".vsc-all input", box);
  const when = (t) => t ? new Date(t * (t < 1e12 ? 1000 : 1)).toLocaleString(LANG, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
  const fill = () => {
    const term = q.value.trim().toLowerCase();
    const chats = vscChats(all?.checked).filter((c) => !term || (c.title || "").toLowerCase().includes(term));
    list.innerHTML = chats.length ? "" : `<div class="muted vsc-empty">${root && !all?.checked ? L`Nessuna chat in ${esc(shortPath(root))}` : tr("Nessuna chat")}</div>`;
    for (const c of chats) {
      const it = document.createElement("div");
      it.className = "vsc-item" + (state.chat?.id === c.id ? " active" : "");
      it.innerHTML = `<span class="t" title="${esc(c.title || "")}">${esc(c.title || tr("Chat"))}</span><small class="muted">${esc(when(c.updated))}</small>` +
        L`<button data-del title="Sposta nel cestino">🗑</button>`;
      it.addEventListener("click", (e) => {
        if (e.target.closest("[data-del]")) {
          ask(L`Spostare "${c.title || tr("Chat")}" nel cestino?`, { ok: tr("🗑 Elimina"), danger: true }).then((y) => {
            if (!y) return;
            if (state.streaming?.chat.id === c.id) return toast(tr("Questa chat sta rispondendo: fermala prima di eliminarla"));
            send("delete_chat", { id: c.id });
            state.chats = state.chats.filter((x) => x.id !== c.id); fill();
            if (state.chat?.id === c.id) newChat();
          });
          return;
        }
        closeVscHistory();
        send("load_chat", { id: c.id });
      });
      list.appendChild(it);
    }
  };
  q.addEventListener("input", fill);
  all?.addEventListener("change", fill);
  fill();
  document.body.appendChild(box);
  q.focus();
  setTimeout(() => document.addEventListener("click", function close(e) {
    if (!box.isConnected) return document.removeEventListener("click", close);
    if (!box.contains(e.target) && !e.target.closest(".dialog, dialog")) { box.remove(); document.removeEventListener("click", close); }
  }), 0);
  box.addEventListener("keydown", (e) => { if (e.key === "Escape") closeVscHistory(); });
}
/* il file aperto in VS Code (come Claude Code): l'estensione manda percorso, righe selezionate o visibili e il loro
   testo; ⧉ sotto la casella dice cosa vede il modello, un clic lo esclude dalla prossima domanda */
const ide = { info: null, on: true };
const ideName = (i) => (i.rel || i.path || "").split("/").pop();
function ideLabel(i) {
  const r = i.sel || i.vis;
  if (!i.sel && i.whole) return ideName(i) + " · " + tr("tutto");   // anteprima: il file intero
  if (!i.sel && i.view) return ideName(i) + `:${i.view.a}-${i.view.b}`;   // le righe sullo schermo
  return ideName(i) + (r ? (r.a === r.b ? `:${r.a}` : `:${r.a}-${r.b}`) : "");
}
function ideContext() {
  const i = ide.info;
  if (!ide.on || !i?.path) return null;
  return JSON.parse(JSON.stringify(i));
}
function ideText(i) {
  const r = i.sel || i.vis;
  const where = i.sel ? L`righe ${r.a}-${r.b} selezionate` : r && i.preview ? L`aperto in anteprima; qui le righe ${r.a}-${r.b} del file`
    : r && i.view ? L`sullo schermo le righe ${i.view.a}-${i.view.b}; qui le righe ${r.a}-${r.b}` : r ? L`qui le righe ${r.a}-${r.b}` : "";
  const total = i.total ? L`, ${i.total} righe in tutto` : "";
  const more = i.total && r && (r.a > 1 || r.b < i.total) ? " " + tr("Per altre parti del file usa read_open_file.") : "";
  const head = L`[Nell'editor (VS Code) l'utente ha aperto il file ${i.path}` + (where ? ` (${where}${total})` : "") + "]" + more;
  const body = r?.text ? `\n\`\`\`${i.lang || ""}\n${r.text}\n\`\`\`` : "";
  return head + body + "\n" + tr("[Domanda dell'utente:]") + "\n";
}
function renderIde() {
  let b = $("#ide-chip");
  if (!window.STUDIOLO_VSCODE) return;
  if (!b) {
    b = document.createElement("button");
    b.id = "ide-chip";
    b.type = "button";
    b.addEventListener("click", () => { ide.on = !ide.on; renderIde(); });
    $(".cb-left").prepend(b);
  }
  const i = ide.info;
  b.hidden = !i?.path;
  if (!i?.path) return;
  b.classList.toggle("off", !ide.on);
  b.textContent = "⧉ " + ideLabel(i);
  b.title = ide.on ? L`Il modello vede ${i.sel ? tr("la selezione di") : tr("la parte visibile di")} ${i.path}. Clic per escluderlo dalla domanda`
    : L`Escluso: clic per far vedere al modello ${i.path}`;
}
window.studioloEditor = (info) => { ide.info = info && info.path ? info : null; renderIde(); };

/* barra in alto compatta: gli interruttori in un menu ⚙︎ "Strumenti", la casella con meno icone (il resto in ⋯) */
function compactVSCode() {
  const tb = document.createElement("div");
  tb.className = "vsc-bar";
  tb.innerHTML = L`<button id="vsc-tools" title="Strumenti che il modello può usare">🧰 <span class="n"></span></button>`;
  const pop = document.createElement("div");
  pop.className = "vsc-pop vsc-tools-pop";
  pop.hidden = true;
  for (const sw of [...document.querySelectorAll("header label.switch, .plus-pop label.switch")]) { sw.classList.remove("plus-switch"); pop.appendChild(sw); }
  document.querySelector(".plus-head")?.remove();
  document.body.appendChild(pop);
  $("#mode-select").after(tb);
  const count = () => { $("#vsc-tools .n").textContent = pop.querySelectorAll("input:checked").length; };
  pop.addEventListener("change", count);
  count();
  const place = (pp, anchor, up) => {
    const r = anchor.getBoundingClientRect();
    pp.style.left = Math.max(8, Math.min(r.left, innerWidth - pp.offsetWidth - 8)) + "px";
    pp.style.top = up ? Math.max(8, r.top - pp.offsetHeight - 6) + "px" : (r.bottom + 6) + "px";
  };
  const toggle = (pp, anchor, up) => (e) => {
    e.stopPropagation();
    const show = pp.hidden;
    document.querySelectorAll(".vsc-pop").forEach((x) => (x.hidden = true));
    pp.hidden = !show;
    if (show) place(pp, anchor, up);
  };
  $("#vsc-tools").addEventListener("click", toggle(pop, $("#vsc-tools"), false));
  document.addEventListener("click", (e) => { if (!pop.hidden && !pop.contains(e.target)) pop.hidden = true; });
}

/* ＋ nella casella, come in Claude: allegare, schermo, PDF, ricerca e voce in un menu invece di cinque icone.
   Il microfono resta fuori. Se ricerca o conversazione a voce sono attive, il ＋ si colora */
function composerPlus() {
  const plus = document.createElement("button");
  plus.id = "composer-plus"; plus.type = "button"; plus.className = "icon-btn"; plus.textContent = "＋";
  plus.title = tr("Aggiungi: file, schermo, PDF, ricerca, conversazione a voce");
  const pop = document.createElement("div");
  pop.className = "vsc-pop plus-pop";
  pop.hidden = true;
  $("#attach").before(plus);
  for (const id of ["attach", "screen-btn", "pdf-btn", "research-btn", "conv-btn"]) {
    const b = $("#" + id);
    const row = document.createElement("div");
    row.className = "vsc-more-row";
    row.appendChild(b);
    const lbl = document.createElement("span");
    lbl.textContent = (b.title || "").split(/[:(]/)[0].trim();
    row.appendChild(lbl);
    row.addEventListener("click", (e) => { if (e.target !== b) b.click(); pop.hidden = true; });
    pop.appendChild(row);
  }
  if (document.querySelector("header label.switch")) {
    // nell'app anche gli interruttori degli strumenti stanno qui (in VS Code restano nel menu 🧰)
    const head = document.createElement("div");
    head.className = "plus-head";
    head.textContent = tr("Strumenti che il modello può usare");
    pop.appendChild(head);
    for (const sw of [...document.querySelectorAll("header label.switch")]) { sw.classList.add("plus-switch"); pop.appendChild(sw); }
    pop.addEventListener("click", (e) => { if (e.target.closest("label.switch")) e.stopPropagation(); });   // resta aperto per accenderne più d'uno
  }
  document.body.appendChild(pop);
  const mark = () => plus.classList.toggle("on", !!pop.querySelector("button.on"));
  new MutationObserver(mark).observe(pop, { subtree: true, attributes: true, attributeFilter: ["class"] });
  plus.addEventListener("click", (e) => {
    e.stopPropagation();
    const show = pop.hidden;
    document.querySelectorAll(".vsc-pop").forEach((x) => (x.hidden = true));
    pop.hidden = !show;
    if (show) {
      const r = plus.getBoundingClientRect();
      pop.style.left = Math.max(8, Math.min(r.left, innerWidth - pop.offsetWidth - 8)) + "px";
      pop.style.top = Math.max(8, r.top - pop.offsetHeight - 6) + "px";
    }
  });
  document.addEventListener("click", (e) => { if (!pop.hidden && !pop.contains(e.target)) pop.hidden = true; });
}
/* pallino accanto al modello: verde = in memoria, vuoto = si carica alla prima domanda, rosso = motore spento.
   Si chiede solo lo stato (mai caricare il modello in anticipo) */
function renderModelDot() {
  const dot = $("#model-dot");
  if (!dot) return;
  const st = state.modelStatus, eng = $("#engine-status");
  const model = $("#model-select").value;
  let cls = "wait", tip = eng.textContent || tr("Avvio del motore…");
  const starting = !eng.classList.contains("ok") && !eng.classList.contains("err");   // init sta ancora avviando il motore
  if (state.modelPending || st?.loading) { cls = "wait"; tip = tr("Carico il modello in memoria…"); }
  else if (state.enginePending) { cls = "wait"; tip = state.enginePending === "stop" ? tr("Fermo il motore…") : tr("Avvio del motore…"); }
  else if (starting) { cls = "wait"; }
  else if (eng.classList.contains("err") || (st && !st.ok)) { cls = "err"; tip = L`Motore spento: ${eng.textContent}`; }
  else if (st?.loaded && model && st.loaded.includes(model)) { cls = "on"; tip = L`${mname(model)} è in memoria: risponde subito`; }
  else if (st?.loaded) { cls = "off"; tip = L`Motore pronto. ${mname(model)} si carica alla prima domanda (fino a un paio di minuti)`; }
  else if (eng.classList.contains("ok")) { cls = "off"; tip = eng.textContent; }
  dot.className = cls + (st?.pinned ? " pinned" : "");
  dot.title = tip + (st?.pinned ? " · " + tr("resta in memoria finché non lo togli") : "") + " · " + tr("clic: motore e memoria");
  renderEnginePop();
}
/* clic sul pallino: avviare o fermare il motore, caricare o togliere il modello (resta finché non lo togli) */
function engineState() {
  const st = state.modelStatus, eng = $("#engine-status"), model = $("#model-select").value;
  const engOn = !!(st ? st.ok : eng.classList.contains("ok")) && !eng.classList.contains("err");
  const loaded = !!(st?.loaded && model && st.loaded.includes(model));
  return { engOn, loaded, model, pinned: !!st?.pinned };
}
function renderEnginePop() {
  const pop = $(".vsc-engine-pop");
  if (!pop || pop.hidden) return;
  const e = engineState();
  const dot = (c) => `<span class="pdot ${c}"></span>`;
  const engCls = state.enginePending ? "wait" : e.engOn ? "on" : "err";
  const modCls = state.modelPending || state.modelStatus?.loading ? "wait" : e.loaded ? "on" : "off";
  pop.innerHTML =
    `<div class="erow">${dot(engCls)}<b>${tr("Motore")}</b><span class="muted">${esc(e.engOn ? tr("acceso") : tr("spento"))}</span>` +
      `<button data-eng="${e.engOn ? "stop" : "start"}" ${state.enginePending ? "disabled" : ""}>${e.engOn ? tr("⏻ Ferma") : tr("▶ Avvia")}</button></div>` +
    `<div class="erow">${dot(modCls)}<b>${esc(e.model ? mname(e.model) : tr("Modello"))}</b><span class="muted">${esc(state.modelPending ? tr("carico…") : e.loaded ? tr("in memoria") : tr("non in memoria"))}</span>` +
      `<button data-eng="${e.loaded ? "release" : "load"}" ${state.modelPending || !e.model ? "disabled" : ""}>${e.loaded ? tr("Togli dalla memoria") : tr("Carica in memoria")}</button></div>` +
    `<div class="enote muted">${e.pinned ? (window.STUDIOLO_VSCODE ? tr("📌 Resta in memoria finché non lo togli (anche chiudendo la scheda).") : tr("📌 Resta in memoria finché non lo togli (anche chiudendo Studiolo)."))
      : tr("Senza caricarlo a mano si toglie da solo 5 minuti dopo l'ultima risposta.")}</div>`;
}
function toggleEnginePop(e) {
  if (e.target.closest?.("a")) return;      // un link nello stato del motore (ollama.com/download) si apre e basta
  e.stopPropagation();
  let pop = $(".vsc-engine-pop");
  if (!pop) {
    pop = document.createElement("div");
    pop.className = "vsc-pop vsc-engine-pop";
    pop.hidden = true;
    document.body.appendChild(pop);
    pop.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const b = ev.target.closest("[data-eng]");
      if (!b) return;
      const model = $("#model-select").value, a = b.dataset.eng;
      if (a === "start" || a === "stop") { state.enginePending = a; send(a === "start" ? "engine_start" : "engine_stop"); }
      if (a === "load") { state.modelPending = "load"; send("model_load", { name: model }); }
      if (a === "release") { state.modelPending = "release"; send("model_release", { name: model }); }
      renderModelDot();
    });
    document.addEventListener("click", (ev) => { if (!pop.hidden && !pop.contains(ev.target)) pop.hidden = true; });
  }
  const show = pop.hidden;
  document.querySelectorAll(".vsc-pop").forEach((x) => (x.hidden = true));
  pop.hidden = !show;
  if (show) {
    renderEnginePop();
    pollModelStatus();
    const r = (e.currentTarget || $("#model-dot")).getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(r.left - 40, innerWidth - pop.offsetWidth - 8)) + "px";
    pop.style.top = Math.max(8, r.top - pop.offsetHeight - 10) + "px";
  }
}
function pollModelStatus() {
  if (!document.hidden) send("model_status");
}
function setupModelDot() {
  const dot = document.createElement("button");
  dot.type = "button";
  dot.id = "model-dot";
  dot.addEventListener("click", toggleEnginePop);
  $("#model-select").before(dot);
  new MutationObserver(renderModelDot).observe($("#engine-status"), { childList: true, characterData: true, subtree: true, attributes: true });
  $("#model-select").addEventListener("change", () => { renderModelDot(); pollModelStatus(); });
  setInterval(pollModelStatus, 8000);
  setTimeout(pollModelStatus, 1500);
  renderModelDot();
}

/* ⋯ in alto: guida, esporta e impostazioni in un solo menu (la scheda può essere molto stretta) */
function vscMenu() {
  const old = [$("#vsc-guide"), $("#vsc-settings"), $(".export")];
  const btn = document.createElement("button");
  btn.id = "vsc-menu"; btn.className = "icon-btn"; btn.textContent = "⋯"; btn.title = tr("Altro");
  const pop = document.createElement("div");
  pop.className = "vsc-pop vsc-menu-pop"; pop.hidden = true;
  const items = [["📖 " + tr("Guida"), () => $("#open-guide").click()],
    ["⬇ " + tr("Esporta in Markdown"), () => $('#export-menu [data-exp="md"]').click()],
    ["🗂 " + tr("Dati e spazio"), () => openData()],
    ["⚙ " + tr("Impostazioni"), () => $("#open-settings").click()]];
  for (const [label, fn] of items) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = label;
    b.addEventListener("click", () => { pop.hidden = true; fn(); });
    pop.appendChild(b);
  }
  old.forEach((x) => x && (x.style.display = "none"));
  $("header .vsc-bar:last-child").appendChild(btn);
  document.body.appendChild(pop);
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const show = pop.hidden;
    document.querySelectorAll(".vsc-pop").forEach((x) => (x.hidden = true));
    pop.hidden = !show;
    if (show) { const r = btn.getBoundingClientRect(); pop.style.top = r.bottom + 6 + "px"; pop.style.left = Math.max(8, r.right - pop.offsetWidth) + "px"; }
  });
  document.addEventListener("click", (e) => { if (!pop.hidden && !pop.contains(e.target)) pop.hidden = true; });
}
if (window.STUDIOLO_VSCODE) {
  setupVSCode(); compactVSCode(); renderIde(); vscMenu(); setupModelDot();
} else {
  setupModelDot();      // anche nell'app: il pallino accanto al modello, e lo stato del motore in basso a sinistra apre gli stessi comandi
  $("#engine-status").classList.add("clickable");
  $("#engine-status").title = tr("Clic: avvia o ferma il motore, carica o togli il modello");
  $("#engine-status").addEventListener("click", toggleEnginePop);
}
composerPlus();   // dopo compactVSCode: in VS Code gli interruttori sono già nel menu 🧰

send("init");
