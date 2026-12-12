"use strict";
/* Lingua dell'interfaccia. Il testo sorgente è in italiano; le traduzioni stanno in i18n/<lingua>.js
   come dizionario { "testo italiano": "translation" }.
   - tr("…")   traduce una stringa;
   - L`…${x}…` traduce solo le parti fisse di un template (testo fuori dai tag e title/placeholder/aria-label/alt),
               mai i valori inseriti, quindi i contenuti di chat e documenti restano come sono;
   - translateDom(radice) traduce l'HTML statico di index.html.
   La lingua sta in localStorage ("lang") e nelle impostazioni; cambiarla ricarica la pagina. */
const LANG = (() => {
  const q = new URLSearchParams(location.search).get("lang");
  if (q) return q;
  try { return localStorage.getItem("lang") || "it"; } catch { return "it"; }
})();
const I18N = (window.I18N_DICTS || {})[LANG] || null;
document.documentElement.lang = LANG;

const I18N_ATTRS = new Set(["title", "placeholder", "aria-label", "alt", "data-tip"]);

function i18nRun(s) {
  const core = s.trim();
  if (!core) return s;
  const tr = I18N[core];
  if (tr === undefined) return s;
  const a = s.indexOf(core);
  return s.slice(0, a) + tr + s.slice(a + core.length);
}

/* traduce i pezzi di testo di una sequenza di parti HTML, tenendo lo stato del tag tra una parte e l'altra */
function i18nParts(parts) {
  const st = { tag: false, q: null, name: "", w: false, attr: "" };
  return parts.map((p) => {
    let out = "", buf = "";
    const flush = (translate) => { out += translate ? i18nRun(buf) : buf; buf = ""; };
    for (const ch of p) {
      if (!st.tag) {
        if (ch === "<") { flush(true); out += ch; st.tag = true; st.name = ""; st.w = false; continue; }
        buf += ch; continue;
      }
      if (st.q) {
        if (ch === st.q) { flush(I18N_ATTRS.has(st.attr)); out += ch; st.q = null; continue; }
        buf += ch; continue;
      }
      if (ch === '"' || ch === "'") { st.q = ch; st.attr = st.name; out += ch; continue; }
      if (ch === ">") st.tag = false;
      if (/[\w-]/.test(ch)) { st.name = (st.w ? st.name : "") + ch; st.w = true; } else st.w = false;
      out += ch;
    }
    flush(!st.tag || (st.q && I18N_ATTRS.has(st.attr)));
    return out;
  });
}

function tr(s) {
  if (!I18N || typeof s !== "string") return s;
  const exact = I18N[s.trim()];
  return exact !== undefined ? i18nRun(s) : i18nParts([s])[0];
}

function L(strings, ...vals) {
  const parts = I18N ? i18nParts(strings) : strings;
  let out = parts[0];
  for (let i = 0; i < vals.length; i++) out += vals[i] + parts[i + 1];
  return out;
}

function translateDom(root) {
  if (!I18N) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.parentElement?.closest("script, style, code, pre, textarea")) continue;
    const v = i18nRun(n.nodeValue);
    if (v !== n.nodeValue) n.nodeValue = v;
  }
  for (const el of root.querySelectorAll("[title], [placeholder], [aria-label], [alt], [data-tip]")) {
    for (const a of I18N_ATTRS) if (el.hasAttribute(a)) el.setAttribute(a, i18nRun(el.getAttribute(a)));
  }
}

/* cambia lingua e ricarica la pagina (le chat sono salvate dal programma, non si perde nulla) */
function setLang(lang) {
  try { localStorage.setItem("lang", lang); } catch {}
  if (window.studioloSetLang) return window.studioloSetLang(lang);   // VS Code: la pagina non può navigare
  const u = new URL(location.href);
  u.searchParams.set("lang", lang);
  location.replace(u.href);
}
