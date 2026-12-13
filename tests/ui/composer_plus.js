// ＋ nella casella: allegati, schermo, PDF, ricerca e voce in un menu; il microfono resta fuori
const plus = $("#composer-plus"), pop = $(".plus-pop");
ok(plus && $(".cb-left #mic") && ["attach", "screen-btn", "pdf-btn", "research-btn", "conv-btn"].every((id) => pop.contains($("#" + id))), "cinque comandi nel menu ＋, il microfono fuori");
plus.click(); await wait(10);
ok(!pop.hidden && pop.textContent.includes("Studia un PDF") && pop.textContent.includes("Allega"), "il ＋ apre il menu con i nomi");
sent = []; hook();
[...pop.querySelectorAll(".vsc-more-row")].find((r) => r.textContent.includes("Studia un PDF")).click(); await wait(10);
ok(sent.some((x) => x.op === "pdf_study_open") && pop.hidden, "una voce del menu fa la sua azione e chiude il menu");
$("#research-btn").classList.add("on"); await wait(10);
ok(plus.classList.contains("on"), "con la ricerca attiva il ＋ si colora");
$("#research-btn").classList.remove("on"); await wait(10);
ok(!plus.classList.contains("on"), "e torna normale quando si spegne");
plus.click(); await wait(10); document.body.click(); await wait(10);
ok(pop.hidden, "clic fuori: il menu si chiude");
