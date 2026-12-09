// suggerimenti in inglese: regole e testi
newChat(); $("#tools-toggle").checked = false;
$("#input").value = "analyze this csv and plot the trend"; $("#input").dispatchEvent(new Event("input")); await wait(450);
const t = [...document.querySelectorAll("#hint-chips [data-hint]")].map((b) => b.textContent);
ok(t.includes("📊 Attach the data file") && t.some((x) => x.startsWith("🐍 Turn on Python")), "chip in inglese → " + t);
ok(document.querySelector("#hint-chips .hint-x").title === "Don't suggest it in this chat", "✕ in inglese");
