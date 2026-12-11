// mentre il modello si carica (prima domanda dopo l'avvio) la risposta vuota dice cosa sta succedendo
window.requestAnimationFrame = (f) => setTimeout(f, 0);
newChat();
$("#input").value = "ciao"; sendMessage();
const rid = sent.filter((x) => x.op === "chat").at(-1).rid;
fromBackend({ kind: "wait_note", rid, text: "Carico il modello in memoria…" }); await wait(40);
ok(document.querySelector(".msg:last-child .wait-note")?.textContent.includes("Carico il modello"), "avviso di caricamento visibile");
fromBackend({ kind: "delta", rid, content: "Ciao!", thinking: "" }); await wait(40);
ok(!document.querySelector(".msg:last-child .wait-note"), "sparisce al primo testo");
fromBackend({ kind: "done", rid, stats: {} }); await wait(30);
ok(!("waitNote" in state.chat.messages.at(-1)), "non resta salvato nella chat");
