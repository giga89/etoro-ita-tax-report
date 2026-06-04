const $ = (id) => document.getElementById(id);
const logEl = $("log");
const log = (m) => { logEl.textContent += m + "\n"; logEl.scrollTop = logEl.scrollHeight; };
const status_ = (m) => { $("status").textContent = m; };

let pyodide = null;

async function init() {
  log("Loading Pyodide runtime...");
  pyodide = await loadPyodide({
    indexURL: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/"
  });
  log("Loading micropip + dependencies...");
  await pyodide.loadPackage(["micropip", "openpyxl", "pyyaml"]);
  await pyodide.runPythonAsync(`
import micropip
await micropip.install(["pdfminer.six", "pdfplumber", "jinja2"])
print("deps OK")
`);
  log("Fetching etoro_tax package...");
  const zipResp = await fetch("./etoro_tax.zip");
  if (!zipResp.ok) throw new Error("etoro_tax.zip not found");
  const zipBuf = new Uint8Array(await zipResp.arrayBuffer());
  await pyodide.unpackArchive(zipBuf, "zip", { extractDir: "/pkg" });
  pyodide.runPython(`
import sys
sys.path.insert(0, "/pkg")
import etoro_tax
print("etoro_tax", etoro_tax.__file__)
`);
  $("run").disabled = false;
  $("run").textContent = "Genera report";
  log("Pronto.");
}

async function run() {
  const xlsxFile = $("xlsx").files[0];
  const pdfFile = $("pdf").files[0];
  const year = parseInt($("year").value, 10);
  if (!xlsxFile) { alert("Seleziona l'estratto .xlsx"); return; }

  $("run").disabled = true;
  status_("Elaborazione in corso...");
  log("=".repeat(40));

  // Reset FS
  pyodide.runPython(`
import shutil, os
for d in ("/input","/output"):
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)
`);

  const xlsxBuf = new Uint8Array(await xlsxFile.arrayBuffer());
  pyodide.FS.writeFile("/input/" + xlsxFile.name, xlsxBuf);
  log("Caricato XLSX: " + xlsxFile.name + " (" + xlsxBuf.length + " bytes)");

  if (pdfFile) {
    const pdfBuf = new Uint8Array(await pdfFile.arrayBuffer());
    pyodide.FS.writeFile("/input/taxreport.pdf", pdfBuf);
    log("Caricato PDF: " + pdfFile.name + " (" + pdfBuf.length + " bytes)");
  }

  try {
    await pyodide.runPythonAsync(`
import sys, io
buf = io.StringIO()
old_out, old_err = sys.stdout, sys.stderr
sys.stdout = sys.stderr = buf
try:
    from etoro_tax.cli import main
    main(["--input", "/input", "--output", "/output", "--year", "${year}"])
finally:
    sys.stdout, sys.stderr = old_out, old_err
print(buf.getvalue())
`);
    log("Elaborazione completata.");
    presentDownloads();
    status_("Done.");
  } catch (e) {
    log("ERRORE: " + e.message);
    status_("Errore.");
  } finally {
    $("run").disabled = false;
  }
}

function presentDownloads() {
  const div = $("downloads");
  div.innerHTML = "";
  const files = pyodide.runPython(`
import os
out = []
for root, _, fs in os.walk("/output"):
    for f in fs:
        out.append(os.path.join(root, f))
out
`).toJs();
  for (const p of files) {
    const data = pyodide.FS.readFile(p);
    const name = p.replace(/^\/output\//, "");
    const blob = new Blob([data], { type: name.endsWith(".md") ? "text/markdown" :
                                       name.endsWith(".json") ? "application/json" :
                                       name.endsWith(".csv") ? "text/csv" :
                                       "application/octet-stream" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = name.replace(/\//g, "_"); a.textContent = name;
    div.appendChild(a);
  }
  $("results").style.display = "block";
}

$("run").addEventListener("click", run);
init().catch(e => { log("INIT ERROR: " + e.message); status_("Errore di avvio."); });
