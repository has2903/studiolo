// domande di esempio per i documenti: compaiono con gli allegati, riempiono la casella, e dopo la risposta c'è "Verifica"
newChat();
ok($("#doc-prompts")?.hidden !== false, "senza documenti niente domande di esempio");
fromBackend({ kind: "pdf_text", name: "a.pdf", text: "breve testo", doc: { id: "aaaaaaaa01", name: "a.pdf", pages: 3, tokens: 900 } });
let btns = [...document.querySelectorAll("#doc-prompts .doc-p")];
ok(btns.length === 3 && btns[0].textContent === "Riassunto con le pagine", "un documento: 3 domande per un documento");
fromBackend({ kind: "pdf_text", name: "b.pdf", doc: { id: "aaaaaaaa02", name: "b.pdf", pages: 30, tokens: 40000 } });
btns = [...document.querySelectorAll("#doc-prompts .doc-p")];
ok(btns[0].textContent === "Confronto documento per documento", "due documenti: domande di confronto");
btns[2].click();
const inp = $("#input");
ok(inp.value.startsWith("Come affronta ciascun documento") && inp.value.slice(inp.selectionStart, inp.selectionEnd) === "[l'aspetto che ti interessa]",
  "il clic riempie la casella e seleziona il segnaposto");
inp.value = "Confronta"; sendMessage();
const c = sent.find((x) => x.op === "chat");
ok($("#doc-prompts").hidden, "durante la risposta niente domande");
fromBackend({ kind: "delta", rid: c.rid, content: "Risposta", thinking: "" });
fromBackend({ kind: "done", rid: c.rid, stats: {} });
await wait(50);
btns = [...document.querySelectorAll("#doc-prompts .doc-p")];
ok(btns[0]?.textContent === "✓ Verifica la risposta", "dopo la risposta: verifica");
inp.value = "altro"; inp.dispatchEvent(new Event("input"));
ok($("#doc-prompts").hidden, "mentre scrivi spariscono");
