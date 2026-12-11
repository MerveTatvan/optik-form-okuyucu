// Optik Form Okuyucu - telefon ekranı (/mobil). Kütüphane gerektirmez.
//
// İki çalışma biçimi var:
//   * Sunuculu (varsayılan): fotoğraf bilgisayardaki Flask sunucusuna gönderilir, orada okunur.
//   * İnternetsiz: aynı Python kodu telefonda, bir Web Worker içinde Pyodide (WebAssembly) ile çalışır
//     (offline-worker.js). Statik kopyada (python main.py build-mobile) sunucu yoktur, hep bu mod kullanılır.
(function () {
  "use strict";

  const $ = id => document.getElementById(id);
  const STORE = "ofo-mobil-v2";
  const MAX_SIDE = 2200;                       // gönderilmeden önce fotoğrafın uzun kenarı (piksel)
  const STATIC = !!window.OFO_STATIC;          // sunucusuz statik kopya mı?
  const BASE = STATIC ? "" : "/";
  const PASS = 0.5;                            // geçme oranı (puan / en yüksek puan)

  // ------------------------------------------------------------ durum (telefonda saklanır)
  let state = { exam: "", key: "", penalty: "0", voice: true, batch: false, offline: STATIC, examId: "",
                jobId: "", resultsUrl: "", exams: {}, items: [] };
  try {
    const old = JSON.parse(localStorage.getItem("ofo-mobil-v1") || "null");
    Object.assign(state, old ? { exam: old.exam || "", key: old.key || "", penalty: old.penalty || "0" } : {},
      JSON.parse(localStorage.getItem(STORE) || "{}"));
  } catch (e) { /* gizli sekme vb. */ }
  if (STATIC) state.offline = true;
  const images = new Map();                    // internetsiz sonuç görselleri (yalnızca bu oturumda, bellekte)
  function save() {
    try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { /* yoksay */ }
  }

  // ------------------------------------------------------------ küçük yardımcılar
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "style" && typeof v === "object") Object.assign(n.style, v);
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v);
    }
    kids.flat().forEach(c => { if (c != null && c !== false) n.append(c.nodeType ? c : String(c)); });
    return n;
  }
  const fmt = v => (Math.round(v * 100) / 100).toString().replace(".", ",");
  function buzz(pattern) { try { if (navigator.vibrate) navigator.vibrate(pattern); } catch (e) { /* yoksay */ } }
  function busy(on, text, frac) {
    $("busy").hidden = !on;
    if (text) $("busyText").textContent = text;
    $("progress").hidden = frac == null;
    if (frac != null) $("progressBar").style.width = `${Math.round(frac * 100)}%`;
  }
  const isPdf = f => f.type === "application/pdf" || /\.pdf$/i.test(f.name || "");
  const sidText = sid => !sid || /^\?+$/.test(sid) ? "— (bu formda yok)" : sid;
  const hasSid = sid => sid && !/^\?*$/.test(sid);

  // ------------------------------------------------------------ sesli sonuç
  // iOS konuşmayı yalnızca bir dokunuşun ardından başlatır; ilk dokunuşta sessiz bir cümleyle kilidi açarız.
  let voiceUnlocked = false;
  function unlockVoice() {
    if (voiceUnlocked || !("speechSynthesis" in window)) return;
    try { const u = new SpeechSynthesisUtterance(" "); u.volume = 0; speechSynthesis.speak(u); voiceUnlocked = true; } catch (e) { /* yoksay */ }
  }
  document.addEventListener("click", unlockVoice, { capture: true });
  function turkishVoice() {
    const vs = speechSynthesis.getVoices();
    return vs.find(v => /^tr(-|_|$)/i.test(v.lang)) || null;
  }
  function speak(text) {
    if (!state.voice || !("speechSynthesis" in window)) return;
    try {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "tr-TR"; u.rate = 1.0;
      const v = turkishVoice(); if (v) u.voice = v;
      speechSynthesis.speak(u);
    } catch (e) { /* yoksay */ }
  }
  const spokenNum = v => (Math.round(v * 100) / 100).toString().replace(".", " virgül ");
  function speakItem(it) {
    const parts = [`${spokenNum(it.score)} puan`, `${it.correct} doğru`, `${it.wrong} yanlış`];
    if (it.blank) parts.push(`${it.blank} boş`);
    if (it.multiple) parts.push(`${it.multiple} çift işaret`);
    speak(parts.join(", ") + ".");
  }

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
    if (/[^A-EX]/.test(k)) return "Anahtarda yalnızca A, B, C, D, E ve X (iptal) olabilir.";
    if (k.length > 40) return `Form en fazla 40 soruluk; anahtarda ${k.length} cevap var.`;
    return "";
  }
  function showKeyCount() {
    const k = cleanKey($("key").value);
    $("keyCount").textContent = k ? `${k.length} soru.` : "";
  }
  function setupMsg(kind, text, ...extra) {
    const m = $("setupMsg");
    m.hidden = !text; m.className = "m-msg " + kind;
    m.replaceChildren(...(text ? [text, ...extra] : []));
  }

  function fillSetup() {
    $("exam").value = state.exam || "";
    $("key").value = state.key || "";
    $("penalty").value = state.penalty || "0";
    $("voice").checked = !!state.voice;
    $("batch").checked = !!state.batch;
    $("offline").checked = !!state.offline;
    $("offline").disabled = STATIC;
    showKeyCount();
  }
  function headerText() {
    return state.exam || (state.key ? `${state.key.length} soru` : "QR'dan");
  }
  function showSetup(open) {
    $("setup").hidden = !open;
    $("capture").hidden = open;
    $("examName").textContent = headerText();
    $("modeBadge").hidden = !state.offline;
    if (open) { fillSetup(); $("result").hidden = true; }
  }
  function applyExam(ex, note) {
    // Sınav QR koddan ya da sunucudan geldi: ad, anahtar ve ceza buradan.
    state.exams[ex.id] = { id: ex.id, name: ex.name, form_type: ex.form_type, key: ex.key, wrong_penalty: ex.wrong_penalty || 0 };
    const changed = state.key !== ex.key;
    state.examId = ex.id; state.exam = ex.name; state.key = ex.key;
    state.penalty = String(ex.wrong_penalty || 0);
    if (changed) { state.jobId = ""; state.resultsUrl = ""; }
    save(); fillSetup();
    $("examName").textContent = headerText();
    if (note) setupMsg("ok", note);
  }

  $("key").addEventListener("input", showKeyCount);
  $("examChip").addEventListener("click", () => showSetup($("setup").hidden));
  $("offline").addEventListener("change", () => { if ($("offline").checked) warmUpOffline(); else offlineInfo(""); });
  $("saveSetup").addEventListener("click", () => {
    const k = cleanKey($("key").value);
    const problem = keyProblem(k);
    if (problem) { setupMsg("err", problem); return; }
    const exam = $("exam").value.trim();
    if (k !== state.key || exam !== state.exam) {     // başka sınav: yeni sınıf listesi
      state.jobId = ""; state.resultsUrl = "";
      if (k !== state.key) state.examId = "";
    }
    state.exam = exam;
    state.key = k;
    state.penalty = $("penalty").value;
    state.voice = $("voice").checked;
    state.batch = $("batch").checked;
    state.offline = STATIC || $("offline").checked;
    if (state.examId && state.exams[state.examId] && state.exams[state.examId].key !== k) state.examId = "";
    save();
    setupMsg("", "");
    showSetup(false);
    if (state.offline) warmUpOffline();
    if (state.voice) speak(k ? `${k.length} soruluk sınav hazır.` : "Anahtar QR koddan okunacak.");
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  $("keyPhoto").addEventListener("change", async ev => {
    const file = ev.target.files[0]; ev.target.value = "";
    if (!file) return;
    if (state.offline) { setupMsg("warn", "Anahtar formunu okumak için sunucu gerekir. Anahtarı elle yazın ya da QR'lı form kullanın."); return; }
    busy(true, "Anahtar formu okunuyor…");
    try {
      const fd = new FormData();
      fd.append("key_file", await prepare(file), "anahtar.jpg");
      const r = await fetch(BASE + "api/key", { method: "POST", body: fd });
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

  // QR'lı formu okut: sınav adı, anahtar ve ceza kendiliğinden gelir
  $("qrPhoto").addEventListener("change", async ev => {
    const file = ev.target.files[0]; ev.target.value = "";
    if (!file) return;
    busy(true, "QR kod okunuyor…");
    try {
      if (state.offline) {
        const res = await offlineCall("qr", { data: await (await prepare(file)).arrayBuffer() });
        const ex = res.qr && state.exams[res.qr.id];
        if (!res.qr) { setupMsg("err", "Fotoğrafta QR kod bulunamadı. QR kod net ve kadrajın içinde olsun."); return; }
        if (!ex) { setupMsg("err", `QR kod okundu (${res.qr.name || res.qr.id}) ama bu sınav bu telefonda kayıtlı değil.`); return; }
        applyExam(ex, `QR koddan sınav seçildi: ${ex.name} (${ex.key.length} soru).`);
      } else {
        const fd = new FormData();
        fd.append("file", await prepare(file), "qr.jpg");
        const r = await fetch(BASE + "api/qr", { method: "POST", body: fd });
        const js = await r.json().catch(() => ({}));
        if (!r.ok) {
          const local = js.qr && state.exams[js.qr.id];
          if (local) { applyExam(local, `QR koddan sınav seçildi: ${local.name} (${local.key.length} soru).`); return; }
          setupMsg("err", js.error || "QR kod okunamadı."); buzz([80, 60, 80]); return;
        }
        applyExam(js.exam, `QR koddan sınav seçildi: ${js.exam.name} (${js.exam.key.length} soru).`);
      }
      buzz(40); speak(`${state.exam} seçildi.`);
    } catch (e) {
      setupMsg("err", String(e.message || e));
    } finally { busy(false); }
  });

  // QR'lı boş form oluştur
  $("qrCreate").addEventListener("click", async () => {
    const k = cleanKey($("key").value);
    const name = $("exam").value.trim() || "Sınav";
    const ft = $("qrType").value;
    const n = { standart: 40, elif20: 20, elif30: 30 }[ft];
    if (!k || keyProblem(k)) { setupMsg("err", keyProblem(k) || "QR'lı form için önce cevap anahtarını yazın."); return; }
    if (k.length > n) { setupMsg("err", `Bu form ${n} soruluk ama anahtarda ${k.length} cevap var.`); return; }
    busy(true, "QR'lı form hazırlanıyor…");
    try {
      let ex, url;
      if (state.offline) {
        ex = { id: randomId(), name, form_type: ft, key: k, wrong_penalty: parseFloat($("penalty").value) || 0, created: Date.now() / 1000 };
        const res = await offlineCall("qrform", { exam: JSON.stringify(ex) });
        url = URL.createObjectURL(await pngToPdf(res.png));
      } else {
        const fd = new FormData();
        fd.append("exam_name", name); fd.append("key_text", k); fd.append("form_type", ft);
        fd.append("wrong_penalty", $("penalty").value);
        const r = await fetch(BASE + "api/exam", { method: "POST", body: fd });
        const js = await r.json().catch(() => ({}));
        if (!r.ok) { setupMsg("err", js.error || "Form oluşturulamadı."); return; }
        ex = js.exam; url = ex.pdf_url;
      }
      applyExam(ex);
      $("qrOut").replaceChildren(el("div", { class: "m-msg ok" }, `"${ex.name}" sınavı kaydedildi (kimlik ${ex.id}). `,
        el("a", { href: url, download: `${name.replace(/[^\wçğıöşüÇĞİÖŞÜ-]+/g, "_")}_qr_form.pdf`, target: "_blank" }, "PDF'i aç / indir"),
        ". Yazdırıp dağıtın; okurken anahtar kendiliğinden seçilir."));
    } catch (e) {
      setupMsg("err", String(e.message || e));
    } finally { busy(false); }
  });
  function randomId() {
    const a = new Uint8Array(4); crypto.getRandomValues(a);
    return Array.from(a, b => b.toString(16).padStart(2, "0")).join("");
  }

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

  // ------------------------------------------------------------ okuma: sunucu
  async function gradeServer(file, name) {
    const fd = new FormData();
    fd.append("key_mode", "text");
    fd.append("key_text", state.key);
    fd.append("exam_name", state.exam || "");
    fd.append("wrong_penalty", state.penalty || "0");
    fd.append("form_type", "otomatik");          // 40 / 20 / 30 soruluk formu sunucu kendisi tanır
    if (state.jobId) fd.append("job_id", state.jobId);
    if (state.examId) fd.append("exam_id", state.examId);
    fd.append("sheets", isPdf(file) ? file : await prepare(file), name);
    const r = await fetch(BASE + "api/grade", { method: "POST", body: fd });
    const js = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(js.error || `Sunucu hatası (${r.status}).`);
    if (js.exam && !state.key) applyExam(js.exam);          // anahtar QR koddan geldi
    state.jobId = js.job_id; state.resultsUrl = js.results_url;
    return (js.new || []).map(i => {
      const sh = js.sheets[i];
      return { ...sh, img: sh.status === "ok" ? `${BASE}results/${js.job_id}/img/${i}.jpg` : null };
    });
  }

  // ------------------------------------------------------------ okuma: telefonda (Pyodide)
  let worker = null, workerReady = null, callId = 0;
  const pending = new Map();
  function offlineInfo(text) { $("offlineInfo").hidden = !text; $("offlineInfo").textContent = text || ""; }
  function startWorker() {
    if (workerReady) return workerReady;
    worker = new Worker(BASE + "static/offline-worker.js");
    worker.onmessage = ev => {
      const { id, ok, result, error, progress } = ev.data;
      if (progress) { offlineInfo(progress); if ($("busy").hidden === false) $("busyText").textContent = progress; return; }
      const p = pending.get(id); if (!p) return;
      pending.delete(id);
      ok ? p.resolve(result) : p.reject(new Error(error));
    };
    worker.onerror = ev => { offlineInfo("İnternetsiz okuyucu başlatılamadı: " + (ev.message || "bilinmeyen hata")); };
    workerReady = rawCall("init", { bundle: new URL(STATIC ? "omr.zip" : "/offline/omr.zip", location.href).href });
    workerReady.then(() => offlineInfo("İnternetsiz okuyucu hazır. Kâğıtlar telefonda okunuyor."))
      .catch(e => { offlineInfo("İnternetsiz okuyucu yüklenemedi: " + e.message); workerReady = null; worker.terminate(); worker = null; });
    return workerReady;
  }
  function rawCall(cmd, args, transfer) {
    const id = ++callId;
    return new Promise((resolve, reject) => {
      pending.set(id, { resolve, reject });
      worker.postMessage({ id, cmd, ...args }, transfer || []);
    });
  }
  async function offlineCall(cmd, args) {
    await startWorker();
    return rawCall(cmd, args, args.data ? [args.data] : []);
  }
  function warmUpOffline() {
    offlineInfo("İnternetsiz okuyucu yükleniyor (ilk seferde ~25 MB indirilir, sonra telefonda saklanır)…");
    startWorker();
    // PDF okuyucuyu da şimdiden indir ki internet yokken PDF eklenebilsin (service worker saklar)
    ["pdf.min.mjs", "pdf.worker.min.mjs"].forEach(f => fetch(PDFJS + f).catch(() => { /* çevrimdışı */ }));
  }
  async function gradeOffline(blob, name) {
    const res = JSON.parse(await offlineCall("grade", {
      data: await blob.arrayBuffer(), name, key: state.key, exam: state.exam, penalty: parseFloat(state.penalty) || 0,
      exams: JSON.stringify(state.exams),
    }));
    if (res.exam && !state.key) applyExam(res.exam);
    if (res.image) {
      const url = URL.createObjectURL(await (await fetch(res.image)).blob());
      res.img = url; delete res.image;
    }
    return [res];
  }
  // PDF -> sayfa görüntüleri (internetsiz modda; pdf.js gerektiğinde yüklenir)
  const PDFJS = "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/";
  let pdfjs = null;
  async function pdfPages(file) {
    if (!pdfjs) {
      pdfjs = await import(PDFJS + "pdf.min.mjs");
      pdfjs.GlobalWorkerOptions.workerSrc = PDFJS + "pdf.worker.min.mjs";
    }
    const doc = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
    const out = [];
    for (let i = 1; i <= Math.min(doc.numPages, 200); i++) {
      const page = await doc.getPage(i);
      const vp = page.getViewport({ scale: 200 / 72 });
      const c = document.createElement("canvas"); c.width = vp.width; c.height = vp.height;
      const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height);
      await page.render({ canvasContext: g, viewport: vp }).promise;
      out.push({ blob: await new Promise(ok => c.toBlob(ok, "image/jpeg", 0.92)),
                 name: doc.numPages > 1 ? `${file.name} - s.${i}` : file.name });
    }
    return out;
  }

  // ------------------------------------------------------------ kâğıt okuma (tek ya da toplu)
  async function gradeFiles(files) {
    files = Array.from(files || []).filter(Boolean);
    if (!files.length) return;
    if (keyProblem(state.key)) { showSetup(true); setupMsg("err", keyProblem(state.key)); return; }
    const added = [], rejected = [];
    let last = null, fatal = null;
    try {
      // internetsiz modda PDF'ler önce sayfalara açılır
      let jobs = [];
      for (const f of files) {
        if (state.offline && isPdf(f)) {
          busy(true, `${f.name} sayfalara ayrılıyor…`);
          (await pdfPages(f)).forEach(p => jobs.push({ blob: p.blob, name: p.name }));
        } else jobs.push({ file: f, name: isPdf(f) ? (f.name || "formlar.pdf") : (f.name && files.length > 1 ? f.name : `kagit_${state.items.length + jobs.length + 1}.jpg`) });
      }
      for (let i = 0; i < jobs.length; i++) {
        const j = jobs[i];
        const label = jobs.length > 1 ? `${i + 1}/${jobs.length} okunuyor…` : (state.offline ? "Telefonda okunuyor…" : "Form okunuyor ve puanlanıyor…");
        busy(true, label, jobs.length > 1 ? i / jobs.length : null);
        const sheets = state.offline ? await gradeOffline(j.blob || await prepare(j.file), j.name) : await gradeServer(j.file, j.name);
        for (const sh of sheets) {
          if (sh.status !== "ok") { rejected.push(sh); continue; }
          const it = toItem(sh);
          state.items.unshift(it); added.push(it); last = it;
        }
        save(); renderSession();
      }
    } catch (e) {
      fatal = e.message || String(e);
      if (/Failed to fetch|NetworkError|Load failed/i.test(fatal))
        fatal = "Sunucuya bağlanılamadı. Telefon ile bilgisayar aynı Wi-Fi ağında mı, sunucu açık mı? (İnternetsiz modu da deneyebilirsiniz.)";
    } finally { busy(false); }

    if (!added.length) {
      if (fatal) { renderError(fatal); buzz([120, 80, 120]); return; }
      renderNotForm(rejected[0] || {}); buzz([120, 80, 120]);
      speak("Bu fotoğraf uygun bir optik form değil.");
      return;
    }
    const note = (added.length > 1 || rejected.length || fatal) ? summaryNote(added.length, rejected, fatal) : null;
    if (state.batch) renderCompact(last, note); else renderOk(last, note);
    if (added.length === 1) speakItem(last);
    else speak(`${added.length} kâğıt okundu. Sınıf ortalaması ${spokenNum(classStats().mean)}.`);
    buzz(60);
  }
  function toItem(sh) {
    const it = {
      id: randomId(), n: state.items.length + 1, time: Date.now(), sid: sh.student_id, score: sh.score, max: sh.max_score,
      correct: sh.correct, wrong: sh.wrong, blank: sh.blank, multiple: sh.multiple, answers: sh.answers,
      key: sh.key || state.key, warnings: sh.warnings || [], page: sh.name && /\.pdf/i.test(sh.name) ? sh.name : "",
      img: sh.img && !sh.img.startsWith("blob:") ? sh.img : null, url: state.offline ? null : state.resultsUrl, name: "",
    };
    if (sh.img && sh.img.startsWith("blob:")) images.set(it.id, sh.img);
    return it;
  }
  const imgOf = it => images.get(it.id) || it.img;
  function summaryNote(nOk, rejected, fatal) {
    return el("div", { class: rejected.length || fatal ? "m-warn" : "m-msg ok" },
      `${nOk + rejected.length} sayfadan ${nOk} tanesi puanlandı, listeye eklendi.`,
      ...rejected.map(sh => el("div", {}, `${sh.name}: ${(sh.message || "").replace(/^Bu fotoğraf uygun bir optik form değil\.\s*/, "uygun bir optik form değil. ")}`)),
      fatal ? el("div", {}, fatal) : null);
  }
  ["photo", "gallery", "pdf"].forEach(id => $(id).addEventListener("change", ev => {
    const fs = Array.from(ev.target.files); ev.target.value = ""; gradeFiles(fs);
  }));

  // ------------------------------------------------------------ sonuç ekranları
  function shutterButton(label) {
    return el("label", { class: "btn primary" }, el("input", { type: "file", accept: "image/*", capture: "environment", style: "display:none",
      onchange: ev => { const f = Array.from(ev.target.files); ev.target.value = ""; gradeFiles(f); } }), label);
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
  function renderCompact(it, note) {
    const fail = it.max && it.score / it.max < PASS;
    showResult("ok compact", note,
      el("div", { class: "m-row" },
        el("div", { class: "m-score" }, el("b", { class: fail ? "fail" : "" }, fmt(it.score)), el("span", {}, `/ ${fmt(it.max)}`)),
        el("div", { class: "m-mini" }, `D ${it.correct} · Y ${it.wrong} · B ${it.blank}`, el("br"), hasSid(it.sid) ? `No ${it.sid}` : `${it.n}. kâğıt`)),
      el("div", { class: "m-actions" }, shutterButton("📷 Sıradakini çek"),
        el("button", { class: "btn", type: "button", onclick: () => renderOk(it) }, "Ayrıntı")));
  }
  function renderOk(it, note) {
    const fail = it.max && it.score / it.max < PASS;
    const dup = isDuplicate(it);
    const img = imgOf(it);
    showResult("ok", note || null,
      it.page ? el("p", { class: "hint" }, it.page) : null,
      el("div", { class: "m-score" }, el("b", { class: fail ? "fail" : "" }, fmt(it.score)), el("span", {}, `/ ${fmt(it.max)} puan`)),
      el("div", { class: "m-sid" }, "Öğrenci No: ", el("b", { class: "mono" }, sidText(it.sid))),
      el("label", { class: "field m-name" }, "Öğrenci adı (isteğe bağlı)",
        el("input", { type: "text", value: it.name || "", maxlength: "60", placeholder: "ör. Ayşe Yılmaz",
          onchange: ev => { it.name = ev.target.value.trim(); save(); renderSession(); } })),
      dup ? el("div", { class: "m-warn" }, "Bu öğrenci numarası listede zaten var; aynı kâğıt iki kez okunmuş olabilir.") : null,
      el("div", { class: "m-counts" },
        el("div", { class: "c-ok" }, el("b", {}, it.correct), el("span", {}, "Doğru")),
        el("div", { class: "c-bad" }, el("b", {}, it.wrong), el("span", {}, "Yanlış")),
        el("div", {}, el("b", {}, it.blank), el("span", {}, "Boş")),
        el("div", { class: "c-mul" }, el("b", {}, it.multiple), el("span", {}, "Çift"))),
      ...it.warnings.map(w => el("div", { class: "m-warn" }, w)),
      img ? el("img", { src: img, alt: "Puanlanmış form: yeşil doğru, kırmızı yanlış, turuncu çift işaret", loading: "lazy",
        onerror: ev => { ev.target.replaceWith(el("p", { class: "hint" }, "Kontrol görseli artık yok.")); } })
        : el("p", { class: "hint" }, "Kontrol görseli bu oturumda yok."),
      el("p", { class: "legend" }, el("span", { class: "sw g" }), " doğru ", el("span", { class: "sw r" }), " yanlış ",
        el("span", { class: "sw o" }), " çift işaret ", el("span", { class: "sw p" }), " şüpheli"),
      el("div", { class: "m-actions" }, shutterButton("📷 Sıradakini çek"),
        el("button", { class: "btn", type: "button", onclick: () => shareItem(it) }, "📤 Paylaş"),
        it.url ? el("a", { class: "btn", href: it.url, target: "_blank", rel: "noopener" }, "Düzelt") : null),
      el("div", { class: "m-actions" }, el("button", { class: "btn", type: "button", onclick: () => speakItem(it) }, "🔊 Tekrar söyle")));
  }

  // ------------------------------------------------------------ sınıf: liste, özet, soru analizi
  function isDuplicate(it) {
    return hasSid(it.sid) && state.items.some(o => o !== it && o.sid === it.sid);
  }
  const who = it => it.name || (hasSid(it.sid) ? it.sid : `${it.n}. kâğıt`);
  function classStats() {
    const items = state.items, scores = items.map(it => it.score).sort((a, b) => a - b);
    const n = scores.length;
    const mean = n ? scores.reduce((s, v) => s + v, 0) / n : 0;
    const median = n ? (n % 2 ? scores[(n - 1) / 2] : (scores[n / 2 - 1] + scores[n / 2]) / 2) : 0;
    const max = Math.max(...items.map(it => it.max || 100), 1);
    const nPass = items.filter(it => it.max && it.score / it.max >= PASS).length;
    const bins = Array(10).fill(0);
    items.forEach(it => { const p = it.max ? it.score / it.max : 0; bins[Math.min(9, Math.max(0, Math.floor(p * 10)))]++; });
    return { n, mean, median, min: n ? scores[0] : 0, max: n ? scores[n - 1] : 0, top: max, nPass, bins };
  }
  function questionStats() {
    // Yalnızca güncel anahtarla okunan kâğıtlar (farklı sınavlar karışmasın)
    const key = state.key || (state.items[0] && state.items[0].key) || "";
    const items = state.items.filter(it => (it.key || key) === key && it.answers);
    return Array.from(key, (k, q) => {
      const counts = { A: 0, B: 0, C: 0, D: 0, E: 0, "-": 0, "*": 0 };
      items.forEach(it => { const a = it.answers[q] || "-"; counts[a in counts ? a : "-"]++; });
      const n = items.length;
      const correct = k === "X" ? n : counts[k] || 0;
      const wrongOpts = "ABCDE".split("").filter(o => o !== k).sort((a, b) => counts[b] - counts[a]);
      return { q: q + 1, key: k, n, p: n ? correct / n : 0, blank: counts["-"], multi: counts["*"],
               top: wrongOpts[0] && counts[wrongOpts[0]] ? [wrongOpts[0], counts[wrongOpts[0]]] : null };
    });
  }
  function renderSession() {
    const items = state.items;
    $("session").hidden = items.length === 0;
    if (!items.length) return;
    const st = classStats();
    $("sessCount").textContent = `(${items.length} kâğıt)`;
    $("sessAvg").textContent = `Ort. ${fmt(st.mean)}`;
    $("sessList").replaceChildren(...items.map(it => el("li", { onclick: () => renderOk(it) },
      el("span", { class: "who" }, el("b", {}, who(it)),
        el("span", {}, `${it.n}. kâğıt · D ${it.correct} · Y ${it.wrong} · B ${it.blank}${it.page ? " · " + it.page : ""}`),
        isDuplicate(it) ? el("span", { class: "dup" }, "aynı numara iki kez") : null),
      el("span", { class: "pts" + (it.max && it.score / it.max < PASS ? " fail" : "") }, fmt(it.score)))));
    renderSummary(st);
    renderQuestions();
    $("openDesk").hidden = !state.resultsUrl || state.offline;
    if (state.resultsUrl) $("openDesk").href = state.resultsUrl;
    $("xlsxBtn").hidden = state.offline || !state.jobId;
  }
  function renderSummary(st) {
    const peak = Math.max(...st.bins, 1);
    const tiles = [["Kâğıt", st.n], ["Ortalama", fmt(st.mean)], ["Medyan", fmt(st.median)],
                   ["En yüksek", fmt(st.max)], ["En düşük", fmt(st.min)], ["Geçen", `${st.nPass}/${st.n}`]];
    $("summaryPanel").replaceChildren(
      el("div", { class: "m-tiles" }, ...tiles.map(([l, v]) => el("div", {}, el("b", {}, v), el("span", {}, l)))),
      el("h3", { class: "m-sub" }, "Not dağılımı (puan yüzdesi)"),
      el("div", { class: "m-hist", role: "img", "aria-label": "Not dağılımı: " + st.bins.map((c, i) => `${i * 10}-${i * 10 + 10}: ${c}`).join(", ") },
        ...st.bins.map((c, i) => el("div", { class: "m-bar" + (i < PASS * 10 ? " low" : "") },
          el("span", { class: "m-bar-n" }, c || ""),
          el("i", { style: { height: `${(c / peak) * 100}%` } }),
          el("span", { class: "m-bar-l" }, i * 10)))),
      el("p", { class: "hint" }, `Geçme sınırı: puanın %${PASS * 100}'i. Kırmızı sütunlar sınırın altı.`));
  }
  function renderQuestions() {
    const qs = questionStats();
    if (!qs.length || !qs[0].n) {
      $("questionsPanel").replaceChildren(el("p", { class: "hint" }, "Soru analizi için cevap anahtarı gerekli."));
      return;
    }
    const worst = qs.filter(q => q.key !== "X" && q.p < 1).sort((a, b) => a.p - b.p).slice(0, 5);
    $("questionsPanel").replaceChildren(
      el("h3", { class: "m-sub" }, "En çok yanlış yapılan sorular"),
      worst.length ? null : el("p", { class: "hint" }, "Bütün soruları herkes doğru yaptı."),
      el("ol", { class: "m-worst" }, ...worst.map(q => el("li", {},
        el("b", {}, `${q.q}. soru`), ` · doğru cevap ${q.key} · bilen %${Math.round(q.p * 100)}`,
        q.top ? el("span", { class: "muted" }, ` · en çok seçilen yanlış: ${q.top[0]} (${q.top[1]} kişi)`) : null))),
      el("h3", { class: "m-sub" }, `Tüm sorular (bilen yüzdesi, ${qs[0].n} kâğıt)`),
      el("div", { class: "m-qgrid" }, ...qs.map(q => el("div", { class: "m-q" + (q.p < 0.3 ? " hard" : q.p > 0.8 ? " easy" : ""),
          title: `${q.q}. soru: anahtar ${q.key}, bilen %${Math.round(q.p * 100)}, boş ${q.blank}, çift ${q.multi}` },
        el("span", {}, q.q), el("i", { style: { width: `${q.p * 100}%` } }), el("b", {}, `%${Math.round(q.p * 100)}`)))),
      el("p", { class: "hint" }, "Kırmızı: sınıfın %30'undan azı bildi (zor ya da hatalı soru olabilir). Yeşil: %80'den fazlası bildi."));
  }
  document.querySelectorAll(".m-tabs button").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll(".m-tabs button").forEach(x => x.setAttribute("aria-selected", x === b ? "true" : "false"));
    document.querySelectorAll("[data-panel]").forEach(p => { p.hidden = p.dataset.panel !== b.dataset.tab; });
  }));

  // ------------------------------------------------------------ paylaşma
  function itemText(it) {
    return `${state.exam || "Sınav"} - ${who(it)}: ${fmt(it.score)}/${fmt(it.max)} puan ` +
      `(D ${it.correct}, Y ${it.wrong}, B ${it.blank}${it.multiple ? ", çift " + it.multiple : ""})`;
  }
  function classText() {
    const st = classStats();
    const lines = [`${state.exam || "Sınav"} sonuçları (${st.n} kâğıt)`,
      `Ortalama ${fmt(st.mean)} · Medyan ${fmt(st.median)} · En yüksek ${fmt(st.max)} · En düşük ${fmt(st.min)} · Geçen ${st.nPass}/${st.n}`];
    const worst = questionStats().filter(q => q.n && q.key !== "X").sort((a, b) => a.p - b.p).slice(0, 3);
    if (worst.length) lines.push("En zor sorular: " + worst.map(q => `${q.q}. (%${Math.round(q.p * 100)})`).join(", "));
    lines.push("", ...state.items.slice().reverse().map(it => `${who(it)}: ${fmt(it.score)}`));
    return lines.join("\n");
  }
  async function shareFiles(text, files, title) {
    try {
      if (navigator.canShare && files.length && navigator.canShare({ files })) {
        await navigator.share({ title, text, files }); return;
      }
      if (navigator.share) { await navigator.share({ title, text }); return; }
    } catch (e) { if (e && e.name === "AbortError") return; }
    shareFallback(text, files);
  }
  function shareFallback(text, files) {
    // http üzerinden (güvenli olmayan bağlantı) dosya paylaşımı yok: WhatsApp / e-posta / indirme bağlantıları
    const enc = encodeURIComponent(text);
    showSheet(el("h2", {}, "Paylaş"),
      el("p", { class: "hint" }, "Dosyayı doğrudan paylaşmak için sayfanın https ile açılması gerekir. Bu bağlantılar metni gönderir; dosyayı indirip ekleyebilirsiniz."),
      el("div", { class: "m-actions col" },
        el("a", { class: "btn", href: `https://wa.me/?text=${enc}`, target: "_blank", rel: "noopener" }, "WhatsApp"),
        el("a", { class: "btn", href: `mailto:?subject=${encodeURIComponent(state.exam || "Sınav sonuçları")}&body=${enc}` }, "E-posta"),
        el("button", { class: "btn", type: "button", onclick: () => navigator.clipboard && navigator.clipboard.writeText(text).then(() => buzz(30)) }, "Metni kopyala"),
        ...files.map(f => el("a", { class: "btn", href: URL.createObjectURL(f), download: f.name }, `${f.name} indir`))));
  }
  function showSheet(...kids) {
    const back = el("div", { class: "m-sheet-back", onclick: ev => { if (ev.target === back) back.remove(); } },
      el("div", { class: "m-sheet" }, ...kids, el("button", { class: "btn m-wide", type: "button", onclick: () => back.remove() }, "Kapat")));
    document.body.append(back);
  }
  async function shareItem(it) {
    const files = [];
    const src = imgOf(it);
    if (src) { try { const b = await (await fetch(src)).blob(); files.push(new File([b], `${who(it).replace(/\W+/g, "_")}_sonuc.jpg`, { type: "image/jpeg" })); } catch (e) { /* görsel yok */ } }
    shareFiles(itemText(it), files, state.exam || "Sınav sonucu");
  }
  function csvFile() {
    const rows = [["sira", "ogrenci_no", "ad", "puan", "max", "dogru", "yanlis", "bos", "cift_isaret", "cevaplar"]];
    state.items.slice().reverse().forEach(it => rows.push([it.n, hasSid(it.sid) ? it.sid : "", it.name || "", fmt(it.score), fmt(it.max),
      it.correct, it.wrong, it.blank, it.multiple, it.answers]));
    const csv = "﻿" + rows.map(r => r.map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";")).join("\r\n");
    return new File([csv], `${(state.exam || "sonuclar").replace(/[^\wçğıöşüÇĞİÖŞÜ-]+/g, "_")}.csv`, { type: "text/csv" });
  }
  async function xlsxFile() {
    if (state.offline || !state.jobId) return null;
    const r = await fetch(`${BASE}results/${state.jobId}/export.xlsx`);
    if (!r.ok) return null;
    return new File([await r.blob()], `${(state.exam || "sonuclar").replace(/[^\wçğıöşüÇĞİÖŞÜ-]+/g, "_")}.xlsx`,
      { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  }
  function download(file) {
    const a = el("a", { href: URL.createObjectURL(file), download: file.name });
    document.body.append(a); a.click(); a.remove();
  }
  $("shareClassBtn").addEventListener("click", async () => {
    busy(true, "Hazırlanıyor…");
    let x = null; try { x = await xlsxFile(); } catch (e) { /* çevrimdışı */ } finally { busy(false); }
    shareFiles(classText(), [x || csvFile()], `${state.exam || "Sınav"} sonuçları`);
  });
  $("csvBtn").addEventListener("click", () => download(csvFile()));
  $("xlsxBtn").addEventListener("click", async () => {
    busy(true, "Excel hazırlanıyor…");
    try {
      const x = await xlsxFile();
      if (x) download(x); else renderError("Excel dosyası alınamadı (sınıf listesi sunucuda bulunamadı). CSV'yi kullanın.");
    } finally { busy(false); }
  });
  $("clearBtn").addEventListener("click", () => {
    if (!confirm("Okunan kâğıtların listesi bu telefondan silinsin mi?")) return;
    state.items = []; state.jobId = ""; state.resultsUrl = ""; images.clear(); save(); renderSession(); $("result").hidden = true;
  });

  // ------------------------------------------------------------ PNG -> tek sayfalık A4 PDF (internetsiz QR'lı form)
  async function pngToPdf(pngBytes) {
    const bmp = await createImageBitmap(new Blob([pngBytes], { type: "image/png" }));
    const c = document.createElement("canvas"); c.width = bmp.width; c.height = bmp.height;
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(bmp, 0, 0);
    const jpg = new Uint8Array(await (await new Promise(ok => c.toBlob(ok, "image/jpeg", 0.95))).arrayBuffer());
    const W = 595.28, H = 841.89, s = Math.min(W / c.width, H / c.height);
    const dw = c.width * s, dh = c.height * s, dx = (W - dw) / 2, dy = (H - dh) / 2;
    const content = `q ${dw.toFixed(2)} 0 0 ${dh.toFixed(2)} ${dx.toFixed(2)} ${dy.toFixed(2)} cm /Im0 Do Q`;
    const enc = new TextEncoder(), parts = [], offsets = [];
    let len = 0;
    const push = x => { const b = typeof x === "string" ? enc.encode(x) : x; parts.push(b); len += b.length; };
    push("%PDF-1.4\n");
    const obj = (n, body, stream) => {
      offsets[n] = len;
      push(`${n} 0 obj\n${body}\n`);
      if (stream) { push("stream\n"); push(stream); push("\nendstream\n"); }
      push("endobj\n");
    };
    obj(1, "<< /Type /Catalog /Pages 2 0 R >>");
    obj(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
    obj(3, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>`);
    obj(4, `<< /Type /XObject /Subtype /Image /Width ${c.width} /Height ${c.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpg.length} >>`, jpg);
    obj(5, `<< /Length ${content.length} >>`, enc.encode(content));
    const xref = len;
    push(`xref\n0 6\n0000000000 65535 f \n${offsets.slice(1).map(o => String(o).padStart(10, "0") + " 00000 n \n").join("")}`);
    push(`trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
    return new Blob(parts, { type: "application/pdf" });
  }

  // ------------------------------------------------------------ başlangıç
  if (STATIC) { $("offlineRow").hidden = false; }
  showSetup(state.items.length === 0 && !state.key && !state.examId);
  renderSession();
  if (state.offline) warmUpOffline();

  // Ana ekrana eklenebilir uygulama + internetsiz önbellek (yalnızca https veya localhost'ta çalışır)
  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register(STATIC ? "sw.js?static=1" : "/sw.js").catch(() => { /* zorunlu değil */ });
  } else if (!STATIC) {
    $("offline").parentElement.title = "Sayfa http ile açıldığı için internetsiz dosyalar her açılışta bilgisayardan yüklenir.";
  }
})();
