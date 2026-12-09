// guida iniziale in inglese: i passi con testo generato (modello consigliato, pronto, prove)
openWelcome(1);
state.models = [];
mdInfo = { models: [], gpu: { name: "RTX 4070", used: 500, total: 12282 }, suggested: [{ name: "gemma4:12b", desc: "x", size: "≈8 GB" }] };
$("#engine-status").classList.remove("err");
renderWzModel();
const t1 = $("#wz-model").textContent;
ok(/Your graphics card: RTX 4070/.test(t1) && /I recommend gemma4:12b/.test(t1) && /Download/.test(t1), "consiglio in inglese: " + t1);
state.models = ["gemma4:12b"]; renderWzModel();
ok(/Ready: you already have/.test($("#wz-model").textContent), "pronto in inglese: " + $("#wz-model").textContent);
wzShow(3);
ok(/Fourier transform/.test($(".wz-try").textContent) && $("#wz-next").textContent === "Start", "prove e Inizia in inglese");
wzShow(2); wzDone("web");
ok(/Done/.test($('#welcome [data-wz="web"]').textContent), "Fatto in inglese");
finishWelcome();
