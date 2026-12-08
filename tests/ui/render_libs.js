// le librerie della pagina (marked, DOMPurify, KaTeX, highlight.js, mermaid) disegnano una risposta completa
const errs = []; window.addEventListener("error", (e) => errs.push(e.message));
newChat();
$("#input").value = "mostra"; sendMessage();
const c = sent.find((x) => x.op === "chat");
const md = [
  "## Titolo", "", "Testo **forte** e *corsivo*, formula $E=mc^2$ e", "", "$$\\int_0^1 x^2\\,dx = \\tfrac13$$", "",
  "| a | b |", "|---|---|", "| 1 | 2 |", "",
  "```python", "def f(x):", "    return x * 2", "```", "",
  "```mermaid", "graph TD", "  A[Inizio] --> B[Fine]", "```", "",
  "<img src=x onerror=alert(1)> [link](https://example.org)",
].join("\n");
fromBackend({ kind: "delta", rid: c.rid, content: md, thinking: "" });
fromBackend({ kind: "done", rid: c.rid, stats: {} });
await wait(1500);
const box = [...document.querySelectorAll("#messages .md")].at(-1);
ok(box?.querySelector("h2")?.textContent === "Titolo" && box.querySelector("strong") && box.querySelector("em"), "marked: titoli e stili");
ok(box.querySelector("table td")?.textContent === "1", "marked: tabella");
ok(box.querySelectorAll(".katex").length >= 2 && box.querySelector(".katex-display"), "KaTeX: formula in riga e a blocco");
ok(box.querySelector(".codeblock[data-lang=python] .hljs-keyword"), "highlight.js: codice colorato");
ok(!box.querySelector("img[onerror]"), "DOMPurify: niente attributi pericolosi");
ok(box.querySelector("a[href='https://example.org']"), "link");
await wait(2500);
ok(box.querySelector(".codeblock[data-kind=mermaid] svg, .mermaid svg, svg[id^=mmd-]"), "mermaid: diagramma disegnato");
ok(!errs.length, "nessun errore JS: " + errs.join(" | "));
