fromBackend({ kind: "chats", chats: [{ id: "A", title: "Prima", updated: 2 }, { id: "B", title: "Seconda", updated: 1 }] });
await wait(30); hook();
const del = document.querySelector("[data-ci=del]");
del.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true })); del.click();
ok(!!$("#ask-pop"), "eliminare una chat apre il riquadro piccolo");
ok(!document.querySelector("dialog[open]"), "nessuna finestra a tutto schermo");
$("#ask-pop [data-ap=no]").click(); await wait(20);
ok(!$("#ask-pop") && !sent.some((x) => x.op === "delete_chat"), "Annulla non elimina");
del.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true })); del.click();
$("#ask-pop [data-ap=ok]").click(); await wait(20);
ok(sent.some((x) => x.op === "delete_chat" && x.id === "A"), "Elimina manda delete_chat");
del.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true })); del.click(); await wait(10);
document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); await wait(10);
ok(!$("#ask-pop"), "Esc chiude");
const p = newGroup(); await wait(10);
$("#ask-pop .ask-input").value = "Lavoro"; $("#ask-pop [data-ap=ok]").click(); await p;
ok(state.groups.some((g) => g.name === "Lavoro"), "nuova categoria con il riquadro di testo");
// dentro una finestra (Gestisci modelli): il riquadro resta tutto dentro, anche per un bottone sul bordo destro
// (la WebView delle prove non ha dimensioni: serve una pagina vera, es. Firefox headless; qui si salta)
if (innerWidth >= 700) {
  const dlg = document.createElement("dialog");
  dlg.innerHTML = `<form><div style="display:flex;justify-content:flex-end"><button type="button" id="edge-btn">Elimina</button></div></form>`;
  document.body.appendChild(dlg); dlg.showModal();
  const btn = $("#edge-btn");
  btn.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
  const p = ask("Eliminare definitivamente qwen3.8:27b dal PC?\nPer riaverlo andrà riscaricato.", { ok: "Elimina", danger: true }); await wait(20);
  const r = $("#ask-pop").getBoundingClientRect(), d = dlg.getBoundingClientRect();
  ok(r.left >= d.left && r.right <= d.right && r.top >= d.top && r.bottom <= d.bottom, `riquadro dentro la finestra (${Math.round(r.left)}-${Math.round(r.right)} in ${Math.round(d.left)}-${Math.round(d.right)})`);
  const okb = $("#ask-pop [data-ap=ok]").getBoundingClientRect();
  ok(okb.right <= d.right, "il bottone Elimina si vede");
  $("#ask-pop [data-ap=no]").click(); await p; dlg.close(); dlg.remove();
}
