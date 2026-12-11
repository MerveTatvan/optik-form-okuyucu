// Optik Form Okuyucu - istemci tarafı küçük yardımcılar (kütüphane gerektirmez)
(function () {
  "use strict";

  // ---- Cevap anahtarı sekmeleri
  const radios = document.querySelectorAll('input[name="key_mode"]');
  function syncTabs() {
    const mode = document.querySelector('input[name="key_mode"]:checked');
    document.querySelectorAll(".tabpane").forEach(p => { p.hidden = !mode || p.dataset.mode !== mode.value; });
  }
  radios.forEach(r => r.addEventListener("change", syncTabs));
  syncTabs();

  // ---- Anahtar harf sayacı
  const keyText = document.querySelector('textarea[name="key_text"]');
  const keyCount = document.getElementById("keyCount");
  function countKey() {
    if (!keyText || !keyCount) return;
    const v = keyText.value.toUpperCase();
    const numbered = v.match(/\d+\s*[-.):=]?\s*[A-EX]\b/g);
    const n = numbered ? numbered.length : (v.replace(/[\s,;|/]+/g, "").length);
    keyCount.textContent = n ? `Şu an ${n} soru.` : "";
  }
  if (keyText) { keyText.addEventListener("input", countKey); countKey(); }

  // ---- Dosya seçimi, sürükle-bırak ve anında form doğrulama
  const input = document.getElementById("sheets");
  const drop = document.getElementById("drop");
  const list = document.getElementById("filelist");
  const note = document.getElementById("checkNote");
  if (input && drop && list) {
    ["dragenter", "dragover"].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove("over"); }));
    drop.addEventListener("drop", ev => {
      if (ev.dataTransfer && ev.dataTransfer.files.length) {
        input.files = ev.dataTransfer.files;
        input.dispatchEvent(new Event("change"));
      }
    });
    input.addEventListener("change", () => {
      list.innerHTML = "";
      const files = Array.from(input.files);
      if (note) note.hidden = files.length === 0;
      files.forEach(f => {
        const li = document.createElement("li");
        const name = document.createElement("span");
        name.className = "fname";
        name.textContent = `${f.name} (${(f.size / 1024 / 1024).toFixed(1)} MB)`;
        const badge = document.createElement("span");
        badge.className = "badge wait";
        badge.textContent = "denetleniyor…";
        li.append(name, badge);
        list.appendChild(li);
        if (/\.zip$/i.test(f.name)) { badge.textContent = "ZIP"; return; }
        validate(f, li, name, badge);
      });
    });
  }

  // Form tipi değişince seçili dosyaları o forma göre yeniden denetle
  const formType = document.getElementById("formType");
  const sheetsInput = document.getElementById("sheets");
  if (formType && sheetsInput) formType.addEventListener("change", () => {
    if (sheetsInput.files.length) sheetsInput.dispatchEvent(new Event("change"));
  });

  // Aynı anda en fazla 3 doğrulama isteği
  let active = 0; const queue = [];
  function validate(file, li, name, badge) {
    queue.push(() => {
      const fd = new FormData(); fd.append("file", file);
      const ft = document.getElementById("formType");
      if (ft) fd.append("form_type", ft.value);
      return fetch("/api/validate", { method: "POST", body: fd })
        .then(r => r.json())
        .then(res => {
          const pages = res.pages || [];
          const bad = pages.filter(p => !p.is_form);
          if (!pages.length) { badge.className = "badge bad"; badge.textContent = "okunamadı"; return; }
          if (!bad.length) {
            badge.className = "badge ok";
            badge.textContent = pages.length > 1 ? `${pages.length} form` : "form";
          } else {
            badge.className = "badge bad";
            badge.textContent = pages.length > 1 ? `${bad.length}/${pages.length} sayfa form değil` : "form değil";
            const why = document.createElement("span");
            why.className = "why";
            why.textContent = bad[0].message;
            name.appendChild(why);
          }
        })
        .catch(() => { badge.className = "badge warn"; badge.textContent = "denetlenemedi"; });
    });
    pump();
  }
  function pump() {
    while (active < 3 && queue.length) {
      active++;
      queue.shift()().finally(() => { active--; pump(); });
    }
  }

  // ---- Gönderirken bekleme ekranı
  const form = document.getElementById("gradeForm");
  if (form) form.addEventListener("submit", () => {
    const b = document.getElementById("submitBtn"); if (b) b.disabled = true;
    const busy = document.getElementById("busy"); if (busy) busy.hidden = false;
  });

  // ---- Tablo sıralama
  document.querySelectorAll("table.sortable").forEach(table => {
    const ths = table.querySelectorAll("th");
    ths.forEach((th, col) => th.addEventListener("click", () => {
      const asc = !th.classList.contains("asc");
      ths.forEach(t => t.classList.remove("asc", "desc"));
      th.classList.add(asc ? "asc" : "desc");
      const body = table.tBodies[0];
      const rows = Array.from(body.rows);
      const val = r => {
        const c = r.cells[col]; if (!c) return "";
        const t = c.textContent.trim(); const n = parseFloat(t.replace(",", "."));
        return isNaN(n) ? t.toLocaleLowerCase("tr") : n;
      };
      rows.sort((a, b) => {
        const x = val(a), y = val(b);
        const cmp = (typeof x === "number" && typeof y === "number") ? x - y : String(x).localeCompare(String(y), "tr");
        return asc ? cmp : -cmp;
      });
      rows.forEach(r => body.appendChild(r));
    }));
  });
})();
