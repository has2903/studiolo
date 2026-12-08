// tre PDF piccoli che insieme non stanno nella memoria: diventano tutti documenti studiati insieme
const big = "x".repeat(40000);
for (const n of ["a.pdf", "b.pdf", "c.pdf"]) fromBackend({ kind: "pdf_text", name: n, text: big, doc: { id: "aaaaaaaa" + n.charCodeAt(0), name: n, pages: 12, tokens: 11428 } });
ok(!$("#attachments").textContent.includes("a parti"), "da soli stanno nella memoria");
newChat(); $("#input").value = "Confronta"; sendMessage();
const c = sent.find((x) => x.op === "chat");
ok(c.docs?.length === 3 && c.docs.every((d) => d.fresh), "insieme passano tutti alla lettura a parti");
ok(!c.messages.at(-1).content.includes("xxxx"), "il testo non finisce nel messaggio");
const rid = c.rid;
fromBackend({ kind: "tool_start", rid, tool: "plan", plan_kind: "papers", title: "Studio di 3 documenti", code: "x", plan: [{ title: "Scheda: a.pdf", brief: "" }, { title: "Scheda: b.pdf", brief: "" }, { title: "Scheda: c.pdf", brief: "" }, { title: "Classificazione e confronto", brief: "" }] });
fromBackend({ kind: "delta", rid: rid + ":w3", content: "### Tabella di confronto\n| # | Documento |\n|---|---|\n| 1 | Rossi 2021 |", thinking: "" });
fromBackend({ kind: "tool_end", rid, code: 0 });
fromBackend({ kind: "done", rid, stats: {} });
await wait(150);
const el = document.querySelector(".msg:last-child");
ok(el.querySelector(".plan-head").textContent.startsWith("📚"), "riquadro 📚");
ok(!!el.querySelector(".plan-sub table"), "la tabella di confronto si vede");
const api = assistantApi(state.chat.messages.at(-1));
ok(api[0].tool_calls[0].function.name === "read_documents" && api[0].tool_calls[0].function.arguments.documents.length === 3, "cronologia: read_documents con i 3 nomi");
