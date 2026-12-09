// file di dati: va al programma, torna con l'anteprima, nel messaggio arrivano percorso e prime righe
newChat();
addFiles([new File(["a;b\n1;2\n"], "misure.csv", { type: "text/csv" })]);
await wait(100);
const op = sent.find((x) => x.op === "data_file");
ok(op && op.name === "misure.csv" && atob(op.data).startsWith("a;b"), "il file va al programma");
fromBackend({ kind: "data_file", name: "misure.csv", path: "/d/files/x/misure.csv", rows: 1, cols: 2,
  text: "**Dati: misure.csv** — file `/d/files/x/misure.csv` (1 righe × 2 colonne)\n| a | b |\n|---|---|\n| 1 | 2 |" });
ok(state.attachments.some((a) => a.dataPath === "/d/files/x/misure.csv"), "diventa un allegato");
$("#input").value = "analizza"; sendMessage();
const c = sent.find((x) => x.op === "chat");
const u = c.messages.at(-1).content;
ok(/\/d\/files\/x\/misure\.csv/.test(u) && /\| 1 \| 2 \|/.test(u) && !/```\n\*\*Dati/.test(u), "nel messaggio: percorso e tabella, non un blocco di codice");
ok(/Dati grezzi\*\*/.test(c.messages[0].content), "gemma sa come rispondere ai dati");
fromBackend({ kind: "done", rid: c.rid, stats: {} });
fromBackend({ kind: "data_file", name: "libro.xlsx", need_libs: true });
await wait(30);
ok(/pandas/.test($("#ask-pop")?.textContent || ""), "senza pandas propone le librerie");
$("#ask-pop [data-ap=cancel]")?.click();
