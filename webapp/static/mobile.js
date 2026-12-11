// Optik Form Okuyucu - telefon kamerası ekranı (/mobil). Kütüphane gerektirmez.
(function () {
  "use strict";

  const $ = id => document.getElementById(id);
  const STORE = "ofo-mobil-v1";
  const MAX_SIDE = 2200;      // gönderilmeden önce fotoğrafın uzun kenarı (piksel)

  // ------------------------------------------------------------ durum (telefonda saklanır)
  let state = { exam: "", key: "", penalty: "0", items: [] };
  try { Object.assign(state, JSON.parse(localStorage.getItem(STORE) || "{}")); } catch (e) { /* gizli sekme vb. */ }
  function save() { try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { /* yoksay */ } }

  // ------------------------------------------------------------ küçük DOM yardımcısı
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") n.className = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v);
    }
    kids.flat().forEach(c => { if (c != null && c !== false) n.append(c.nodeType ? c : String(c)); });
    return n;
  }
  const fmt = v => (Math.round(v * 100) / 100).toString().replace(".", ",");
  function buzz(pattern) { try { if (navigator.vibrate) navigator.vibrate(pattern); } catch (e) { /* yoksay */ } }
  function busy(on, text) { $("busy").hidden = !on; if (text) $("busyText").textContent = text; }

  // ------------------------------------------------------------ cevap anahtarı
  function cleanKey(text) {
    const up = (text || "").toUpperCase().replace(/İ/g, "I");
    const numbered = up.match(/\d+\s*[-.):=]?\s*[A-EX]\b/g);
    if (numbered && numbered.length) {
      const out = [];
      numbered.forEach(m => { const n = parseInt(m, 10); out[n - 1] = m.trim().slice(-1); });
      return Array.from(out, c => c || "?").join("");
    }
    return up.replace(/[\s,;|/.-]+/g, "");
  }
  function keyProblem(k) {
    if (!k) return "Cevap anahtarını yazın ya da anahtar formunun fotoğrafını çekin.";
    if (/[^A-EX]/.test(k)) return "Anahtarda yalnızca A, B, C, D, E ve X (iptal) olabilir.";
    if (k.length > 40) return `Form en fazla 40 soruluk; anahtarda ${k.length} cevap var.`;
    return "";
  }
  function showKeyCount() {
    const k = cleanKey($("key").value);
    $("keyCount").textContent = k ? `${k.length} soru.` : "";
  }
  function setupMsg(kind, text) {
    const m = $("setupMsg");
    m.hidden = !text; m.className = "m-msg " + kind; m.textContent = text || "";
  }

  function fillSetup() {
    $("exam").value = state.exam || "";
    $("key").value = state.key || "";
    $("penalty").value = state.penalty || "0";
    showKeyCount();
  }
  function showSetup(open) {
    $("setup").hidden = !open;
    $("capture").hidden = open;
    $("examName").textContent = state.exam || (state.key ? `${state.key.length} soru` : "—");
    if (open) { fillSetup(); $("result").hidden = true; }
  }

  $("key").addEventListener("input", showKeyCount);
  $("examChip").addEventListener("click", () => showSetup($("setup").hidden));
  $("saveSetup").addEventListener("click", () => {
    const k = cleanKey($("key").value);
    const problem = keyProblem(k);
    if (problem) { setupMsg("err", problem); return; }
    state.exam = $("exam").value.trim();
    state.key = k;
    state.penalty = $("penalty").value;
    save();
    setupMsg("", "");
    showSetup(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  $("keyPhoto").addEventListener("change", async ev => {
    const file = ev.target.files[0]; ev.target.value = "";
    if (!file) return;
    busy(true, "Anahtar formu okunuyor…");
    try {
      const fd = new FormData();
      fd.append("key_file", await prepare(file), "anahtar.jpg");
      const r = await fetch("/api/key", { method: "POST", body: fd });
      const js = await r.json().catch(() => ({}));
      if (!r.ok) { setupMsg("err", js.error || "Anahtar formu okunamadı."); buzz([80, 60, 80]); return; }
      $("key").value = js.key; showKeyCount();
      setupMsg(js.warnings && js.warnings.length ? "warn" : "ok",
        `Anahtar okundu: ${js.n} soru.` + (js.warnings && js.warnings.length ? " " + js.warnings.join(" ") : ""));
      buzz(40);
    } catch (e) {
      setupMsg("err", "Sunucuya bağlanılamadı. Bilgisayardaki sunucu açık mı?");
    } finally { busy(false); }
  });

  // ------------------------------------------------------------ fotoğrafı küçült (hızlı yükleme)
  async function prepare(file) {
    try {
      let src, w, h;
      if (window.createImageBitmap) {
        src = await createImageBitmap(file, { imageOrientation: "from-image" });
        w = src.width; h = src.height;
      } else {
        src = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = URL.createObjectURL(file); });
        w = src.naturalWidth; h = src.naturalHeight;
      }
      const s = Math.min(1, MAX_SIDE / Math.max(w, h));
      if (s === 1 && file.type === "image/jpeg" && file.size < 3e6) return file;
      const c = document.createElement("canvas");
      c.width = Math.round(w * s); c.height = Math.round(h * s);
      c.getContext("2d").drawImage(src, 0, 0, c.width, c.height);
      const blob = await new Promise(ok => c.toBlob(ok, "image/jpeg", 0.9));
      return blob || file;
    } catch (e) {
      return file;  // tarayıcı küçültemezse orijinali gönder
    }
  }

  // ------------------------------------------------------------ kâğıt okuma
  async function grade(file) {
    if (!file) return;
    if (keyProblem(state.key)) { showSetup(true); setupMsg("err", "Önce cevap anahtarını kaydedin."); return; }
    const isPdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name || "");
    busy(true, isPdf ? "PDF okunuyor ve puanlanıyor…" : "Form okunuyor ve puanlanıyor…");
    const name = isPdf ? (file.name || "formlar.pdf") : `kagit_${state.items.length + 1}.jpg`;
    try {
      const fd = new FormData();
      fd.append("key_mode", "text");
      fd.append("key_text", state.key);
      fd.append("exam_name", state.exam || "Sınav");
      fd.append("wrong_penalty", state.penalty || "0");
      fd.append("form_type", "otomatik");   // 40 / 20 / 30 soruluk formu sunucu kendisi tanır
      fd.append("sheets", isPdf ? file : await prepare(file), name);
      const r = await fetch("/api/grade", { method: "POST", body: fd });
      const js = await r.json().catch(() => ({}));
      if (!r.ok) { renderError(js.error || `Sunucu hatası (${r.status}).`); return; }
      const sheets = js.sheets || [];
      if (!sheets.length) { renderError("Sunucudan sonuç gelmedi."); return; }
      const added = [];
      sheets.forEach((sh, i) => {
        if (sh.status !== "ok") return;
        const item = {
          n: state.items.length + 1, time: Date.now(), sid: sh.student_id, score: sh.score, max: sh.max_score,
          correct: sh.correct, wrong: sh.wrong, blank: sh.blank, multiple: sh.multiple, answers: sh.answers,
          warnings: sh.warnings || [], img: `/results/${js.job_id}/img/${i}.jpg`, url: js.results_url,
          page: sheets.length > 1 ? sh.name : "",
        };
        state.items.unshift(item); added.push(item);
      });
      save(); renderSession();
      const rejected = sheets.filter(sh => sh.status !== "ok");
      if (!added.length) { renderNotForm(rejected[0]); buzz([120, 80, 120]); return; }
      renderOk(added[added.length - 1], added.length > 1 || rejected.length ? summary(added.length, rejected) : null);
      buzz(60);
    } catch (e) {
      renderError("Sunucuya bağlanılamadı. Telefon ile bilgisayar aynı Wi-Fi ağında mı, sunucu açık mı?");
    } finally { busy(false); }
  }
  function summary(nOk, rejected) {
    return el("div", { class: rejected.length ? "m-warn" : "m-msg ok" },
      `${nOk + rejected.length} sayfadan ${nOk} tanesi puanlandı, listeye eklendi.`,
      ...rejected.map(sh => el("div", {}, `${sh.name}: ${sh.message}`)));
  }
  ["photo", "gallery", "pdf"].forEach(id => $(id).addEventListener("change", ev => {
    const f = ev.target.files[0]; ev.target.value = ""; grade(f);
  }));

  // ------------------------------------------------------------ sonuç ekranları
  function shutterButton(label) {
    return el("label", { class: "btn primary" }, el("input", { type: "file", accept: "image/*", capture: "environment", style: "display:none",
      onchange: ev => { const f = ev.target.files[0]; ev.target.value = ""; grade(f); } }), label);
  }
  function showResult(cls, ...kids) {
    const box = $("result");
    box.className = "m-result " + cls; box.replaceChildren(...kids.filter(k => k != null && k !== false)); box.hidden = false;
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function renderNotForm(sh) {
    const unreadable = sh.status === "error" || (sh.validation && sh.validation.verdict === "unreadable");
    showResult("bad",
      el("div", { class: "m-bigicon", "aria-hidden": "true" }, "⛔"),
      el("h2", {}, unreadable ? "Fotoğraf okunamadı" : "Bu fotoğraf uygun bir optik form değil"),
      el("p", {}, (sh.message || "").replace(/^Bu fotoğraf uygun bir optik form değil\.\s*/, "")),
      ...(sh.warnings || []).map(w => el("p", {}, w)),
      el("ul", { class: "m-tips" },
        el("li", {}, "Formun dört köşesindeki siyah kareler kadrajda olsun."),
        el("li", {}, "Kâğıdı düz bir zemine koyun, üstüne gölge düşmesin."),
        el("li", {}, "Bu sistemin formlarından birini kullanın (40, 20 ya da 30 soruluk boş form PDF).")),
      el("div", { class: "m-actions" }, shutterButton("Tekrar çek")));
  }
  function renderError(msg) {
    showResult("err", el("div", { class: "m-bigicon", "aria-hidden": "true" }, "⚠️"),
      el("h2", {}, "Bir sorun oldu"), el("p", {}, msg),
      el("div", { class: "m-actions" }, shutterButton("Tekrar dene")));
  }
  function renderOk(it, note) {
    const fail = it.max && it.score / it.max < 0.5;
    const dup = isDuplicate(it);
    showResult("ok", note || null,
      it.page ? el("p", { class: "hint" }, it.page) : null,
      el("div", { class: "m-score" }, el("b", { class: fail ? "fail" : "" }, fmt(it.score)), el("span", {}, `/ ${fmt(it.max)} puan`)),
      el("div", { class: "m-sid" }, "Öğrenci No: ", el("b", { class: "mono" }, sidText(it.sid))),
      dup ? el("div", { class: "m-warn" }, "Bu öğrenci numarası listede zaten var; aynı kâğıt iki kez okunmuş olabilir.") : null,
      el("div", { class: "m-counts" },
        el("div", { class: "c-ok" }, el("b", {}, it.correct), el("span", {}, "Doğru")),
        el("div", { class: "c-bad" }, el("b", {}, it.wrong), el("span", {}, "Yanlış")),
        el("div", {}, el("b", {}, it.blank), el("span", {}, "Boş")),
        el("div", { class: "c-mul" }, el("b", {}, it.multiple), el("span", {}, "Çift"))),
      ...it.warnings.map(w => el("div", { class: "m-warn" }, w)),
      el("img", { src: it.img, alt: "Puanlanmış form: yeşil doğru, kırmızı yanlış, turuncu çift işaret", loading: "lazy",
        onerror: ev => { ev.target.replaceWith(el("p", { class: "hint" }, "Kontrol görseli artık sunucuda yok.")); } }),
      el("p", { class: "legend" }, el("span", { class: "sw g" }), " doğru ", el("span", { class: "sw r" }), " yanlış ",
        el("span", { class: "sw o" }), " çift işaret ", el("span", { class: "sw p" }), " şüpheli"),
      el("div", { class: "m-actions" }, shutterButton("📷 Sıradakini çek"),
        it.url ? el("a", { class: "btn", href: it.url, target: "_blank", rel: "noopener" }, "Düzelt") : null));
  }

  // ------------------------------------------------------------ oturum listesi
  function sidText(sid) { return !sid || /^\?+$/.test(sid) ? "— (bu formda yok)" : sid; }
  function isDuplicate(it) {
    return it.sid && !it.sid.includes("?") && state.items.some(o => o !== it && o.sid === it.sid);
  }
  function renderSession() {
    const items = state.items;
    $("session").hidden = items.length === 0;
    if (!items.length) return;
    $("sessCount").textContent = `(${items.length})`;
    const avg = items.reduce((s, it) => s + it.score, 0) / items.length;
    $("sessAvg").textContent = `Ort. ${fmt(avg)}`;
    $("sessList").replaceChildren(...items.map(it => el("li", { onclick: () => renderOk(it) },
      el("span", { class: "who" }, el("b", {}, /^\?*$/.test(it.sid || "") ? `${it.n}. kâğıt` : it.sid),
        el("span", {}, `${it.n}. kâğıt · D ${it.correct} · Y ${it.wrong} · B ${it.blank}`),
        isDuplicate(it) ? el("span", { class: "dup" }, "aynı numara iki kez") : null),
      el("span", { class: "pts" + (it.max && it.score / it.max < 0.5 ? " fail" : "") }, fmt(it.score)))));
  }
  $("clearBtn").addEventListener("click", () => {
    if (!confirm("Okunan kâğıtların listesi bu telefondan silinsin mi?")) return;
    state.items = []; save(); renderSession(); $("result").hidden = true;
  });
  $("csvBtn").addEventListener("click", () => {
    const rows = [["sira", "ogrenci_no", "puan", "max", "dogru", "yanlis", "bos", "cift_isaret", "cevaplar"]];
    state.items.slice().reverse().forEach(it => rows.push([it.n, it.sid, fmt(it.score), fmt(it.max), it.correct, it.wrong,
      it.blank, it.multiple, it.answers]));
    const csv = "﻿" + rows.map(r => r.map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";")).join("\r\n");
    const a = el("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })),
      download: `${(state.exam || "sonuclar").replace(/[^\wçğıöşüÇĞİÖŞÜ-]+/g, "_")}.csv` });
    document.body.append(a); a.click(); a.remove();
  });

  // ------------------------------------------------------------ başlangıç
  showSetup(keyProblem(state.key) !== "");
  renderSession();

  // Ana ekrana eklenebilir uygulama (yalnızca https veya localhost'ta çalışır)
  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/sw.js").catch(() => { /* zorunlu değil */ });
  }
})();
