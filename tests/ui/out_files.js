// file creati da Python (Word, Excel…): compaiono con Apri e Salva, anche dopo aver ricaricato la chat
newChat();
$("#input").value = "fammi un excel"; sendMessage();
const c = sent.find((x) => x.op === "chat");
fromBackend({ kind: "tool_start", rid: c.rid, code: "wb.save('conti.xlsx')" });
fromBackend({ kind: "tool_end", rid: c.rid, code: 0, images: [{ name: "conti.xlsx", file: "/d/outputs/x/conti.xlsx", size: 5120 }] });
fromBackend({ kind: "delta", rid: c.rid, content: "Ecco il file.", thinking: "" });
fromBackend({ kind: "done", rid: c.rid, stats: {} });
await wait(300);
const f = [...document.querySelectorAll(".out-file")].at(-1);
ok(f && /conti\.xlsx/.test(f.textContent) && /📊/.test(f.textContent), "il file compare con la sua icona");
f.querySelector('[data-outf="open"]').click();
ok(sent.some((x) => x.op === "open_output" && x.path === "/d/outputs/x/conti.xlsx"), "Apri");
f.querySelector('[data-outf="save"]').click();
ok(sent.some((x) => x.op === "save_output" && x.path === "/d/outputs/x/conti.xlsx"), "Salva");
renderChat(); await wait(50);
ok(document.querySelector(".out-file"), "resta dopo aver ridisegnato la chat");
ok(!document.querySelector('.tool-imgs img[alt="conti.xlsx"]'), "non diventa un'immagine rotta");
