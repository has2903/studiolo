// Annulla durante lo scaricamento e la finestra Disinstalla
sent = []; hook();
// scaricamento di un modello: «Annulla» resta lo stesso elemento mentre arriva l'avanzamento (si può cliccare)
fromBackend({ kind: "model_pull", name: "qwen3:4b", status: "pulling", done: 10, total: 100 }); await wait(10);
const stopBtn = $('#md-pulls [data-md="pullstop"]');
fromBackend({ kind: "model_pull", name: "qwen3:4b", status: "pulling", done: 50, total: 100 }); await wait(10);
ok(stopBtn && stopBtn.isConnected && $("#md-pulls .vbar > div").style.width === "50%", "Annulla non viene ricreato a ogni avanzamento");
sent = []; hook();
stopBtn.click(); await wait(10);
ok(sent.some((x) => x.op === "model_pull_stop" && x.name === "qwen3:4b") && stopBtn.disabled, "Annulla ferma lo scaricamento");
fromBackend({ kind: "model_pull", name: "qwen3:4b", finished: true, ok: false, status: "annullato" }); await wait(10);
// Disinstalla: le parti nella cartella del programma seguono il programma, i dati no
$("#uninst-dlg").showModal();
fromBackend({ kind: "uninstall_info", items: [
  { key: "data", label: "Chat, ricordi e impostazioni", desc: "d", paths: ["/p/data"], size: 5, default: true, fixed: false, inside_program: true },
  { key: "images", label: "Modelli per le immagini", desc: "d", paths: ["/p/imagegen"], size: 50, default: false, fixed: false, inside_program: true },
  { key: "models", label: "Modelli scaricati", desc: "d", paths: ["/h/models"], size: 1000, default: false, fixed: false },
  { key: "program", label: "Il programma", desc: "/p", paths: ["/p"], size: 100, default: false, fixed: false }] }); await wait(10);
const prog = $('#un-items [data-un="program"]'); prog.checked = true; prog.dispatchEvent(new Event("change", { bubbles: true })); await wait(10);
ok($('#un-items [data-un="images"]').checked && $('#un-items [data-un="images"]').disabled && !$('#un-items [data-un="data"]').disabled, "con il programma vanno anche le immagini; i dati restano a scelta");
sent = [];
$("#un-go").click(); await wait(10);
$('#ask-pop [data-ap="ok"]').click(); await wait(10);
const un = sent.find((x) => x.op === "uninstall");
ok(un && un.keys.includes("program") && un.keys.includes("images") && !un.keys.includes("models"), "Disinstalla manda solo le parti scelte");
$("#uninst-dlg").close();

