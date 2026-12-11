// İnternetsiz okuma: projenin Python kodunu telefonda Pyodide (WebAssembly) ile çalıştırır.
// Bilgisayardaki sunucuyla BİREBİR aynı kod (omr/ paketi + Elif'in okuyucusu) kullanılır.
// İlk açılışta Pyodide, NumPy ve OpenCV (~25 MB) indirilir; service worker bunları telefonda saklar.
/* global loadPyodide, importScripts */
"use strict";
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/";
let py = null;

function progress(text) { self.postMessage({ progress: text }); }

async function init(bundleUrl) {
  if (py) return true;
  progress("Python (Pyodide) yükleniyor…");
  importScripts(PYODIDE + "pyodide.js");
  py = await loadPyodide({ indexURL: PYODIDE });
  progress("NumPy ve OpenCV yükleniyor (ilk seferde biraz sürer)…");
  await py.loadPackage(["numpy", "opencv-python"]);
  progress("Okuyucu kodu yükleniyor…");
  const r = await fetch(bundleUrl);
  if (!r.ok) throw new Error(`Okuyucu kodu alınamadı (${r.status}).`);
  py.unpackArchive(await r.arrayBuffer(), "zip", { extractDir: "/home/pyodide/app" });
  py.runPython(`
import sys
sys.path.insert(0, "/home/pyodide/app")
from omr import offline
`);
  return true;
}

function writeInput(data) {
  py.FS.writeFile("/tmp/in.bin", new Uint8Array(data));
}

const handlers = {
  init: msg => init(msg.bundle),
  grade: msg => {
    writeInput(msg.data);
    const args = [msg.name || "kagit.jpg", msg.key || "", msg.exam || "", msg.penalty || 0, msg.exams || "{}"];
    py.globals.set("_args", py.toPy(args));
    return py.runPython(`
from pathlib import Path
offline.grade_image(Path("/tmp/in.bin").read_bytes(), *_args)
`);
  },
  qr: msg => {
    writeInput(msg.data);
    const out = py.runPython(`
import json, cv2, numpy as np
from pathlib import Path
from omr import qrform
_img = cv2.imdecode(np.frombuffer(Path("/tmp/in.bin").read_bytes(), np.uint8), cv2.IMREAD_COLOR)
json.dumps({"qr": qrform.decode_qr(_img) if _img is not None else None})
`);
    return JSON.parse(out);
  },
  qrform: msg => {
    py.globals.set("_exam", msg.exam);
    const png = py.runPython("offline.qr_form_png(_exam)");
    const bytes = png.toJs();
    png.destroy();
    return { png: bytes };
  },
};

self.onmessage = async ev => {
  const msg = ev.data;
  try {
    if (msg.cmd !== "init" && !py) throw new Error("Okuyucu henüz hazır değil.");
    const result = await handlers[msg.cmd](msg);
    self.postMessage({ id: msg.id, ok: true, result });
  } catch (e) {
    self.postMessage({ id: msg.id, ok: false, error: String((e && e.message) || e).split("\n").slice(-3).join(" ") });
  }
};
