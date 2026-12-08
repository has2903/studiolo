// interfaccia in inglese: nessun testo italiano nell'HTML statico e nei riquadri più comuni
ok(LANG === "en" && !!I18N, "lingua inglese attiva");
const ITA = /\b(il|lo|gli|della|delle|degli|dalla|nella|nelle|sulla|sono|questo|questa|anche|oppure|già|più|cerca|apri|chiudi|salva|scarica|elimina|nuova|nuovo|pagine|passi|parti|risultati|modello|modelli|memoria|scheda|impostazioni|ricerca|appunti|immagini|errore|annulla|conferma|rifiuta|consenti|cartella|messaggio|risposta|domanda|lingua|voce|motore|guida|chiedi|completat[ie]|interrotto|lette|fonti|parole|cerco|leggo|scrivo|carico)\b/i;
function scan(root, where) {
  const bad = new Set();
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    if (n.parentElement.closest("script, style, #guide, option, .user-text, .md p, .md li, .md td, .md th, .md h3, .plan-goal, .plan-brief")) continue;
    if (ITA.test(n.nodeValue)) bad.add(n.nodeValue.trim().slice(0, 90));
  }
  for (const el of root.querySelectorAll("[title], [placeholder], [aria-label]"))
    for (const a of ["title", "placeholder", "aria-label"]) { const v = el.getAttribute(a); if (v && ITA.test(v)) bad.add(`${a}="${v.slice(0, 80)}"`); }
  ok(bad.size === 0, `${where}: nessun testo italiano` + (bad.size ? " → " + [...bad].join(" | ") : ""));
}
scan(document.body, "pagina iniziale");

newChat(); $("#input").value = "Hello"; sendMessage();
const rid = sent.find((x) => x.op === "chat").rid;
const ev = (o) => fromBackend({ rid, ...o });
ev({ kind: "tool_start", tool: "web", code: "event cameras" });
ev({ kind: "tool_end", code: 0, results: [{ url: "https://example.org", title: "Example", snippet: "text" }], via: "SearXNG" });
ev({ kind: "tool_start", tool: "notes", code: "kalman" }); ev({ kind: "tool_end", code: 0, results: [] });
ev({ kind: "tool_start", tool: "python", code: "print(1)" }); ev({ kind: "tool_out", text: "1\n" }); ev({ kind: "tool_end", code: 1 });
ev({ kind: "tool_start", tool: "doc", fn: "search_document", doc: "paper.pdf", code: "loihi" });
ev({ kind: "tool_end", code: 0, results: [{ page: 3, score: 1, snippet: "Loihi" }], presence: ["- Loihi: paper.pdf p. 3"] });
ev({ kind: "tool_start", tool: "doc", fn: "read_document_pages", doc: "paper.pdf", code: "3-4" }); ev({ kind: "tool_end", code: 0 });
ev({ kind: "tool_start", tool: "memory", code: "likes tea" }); ev({ kind: "tool_end", code: 0 });
ev({ kind: "tool_start", tool: "image", code: "a lighthouse" });
ev({ kind: "tool_end", code: 1, error: "boom" });
ev({ kind: "tool_start", tool: "plan", plan_kind: "doc", title: "paper.pdf", code: "goal", plan: [{ title: "Part 1", brief: "b" }, { title: "Part 2", brief: "b" }] });
ev({ kind: "plan_progress", index: 0, status: "done", secs: 4 }); ev({ kind: "plan_progress", index: 1, status: "running" });
await wait(200);
scan(document.querySelector(".msg:last-child"), "riquadri degli strumenti (in corso)");
ev({ kind: "tool_end", code: 0 });
ev({ kind: "tool_start", tool: "plan", title: "Plan", code: "goal", plan: [{ title: "A", brief: "b" }] });
ev({ kind: "tool_end", code: 1 });
ev({ kind: "done", stats: {} });
await wait(200);
scan(document.querySelector(".msg:last-child"), "riquadri degli strumenti (finiti)");
scan(document.querySelector(".msg:last-child .meta"), "pulsanti sotto la risposta");
ttsLabels(); scan($("#settings"), "impostazioni");
