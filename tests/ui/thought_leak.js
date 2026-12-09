// ragionamento finito nel testo dopo uno strumento: torna nel riquadro del ragionamento
newChat();
$("#input").value = "calcola"; sendMessage();
const c = sent.find((x) => x.op === "chat");
fromBackend({ kind: "delta", rid: c.rid, content: "Uso Python.\n\nthought\n引导用户理解计算过程", thinking: "" });
fromBackend({ kind: "delta", rid: c.rid, content: "，并给出明确结论。\n<channel|>### 2. Calcolo", thinking: "" });
fromBackend({ kind: "done", rid: c.rid, stats: {} });
await wait(300);
const m = state.chat.messages.at(-1);
ok(!/thought|channel/.test(m.content) && /Uso Python\.[\s\S]*### 2\. Calcolo/.test(m.content), "il testo resta pulito");
ok(/明确结论/.test(m.thinking), "il ragionamento va nel suo riquadro");
ok(!/channel\|/.test(document.querySelector(".msg:last-child .bubble")?.textContent || ""), "e non si vede nella risposta");
