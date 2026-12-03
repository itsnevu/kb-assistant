// `npm run dev` → jalankan API Python (port 8000) + Next.js (port 3000) sekaligus.
import { spawn } from "node:child_process";
import { createConnection } from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const py = process.platform === "win32" ? "python" : "python3";

function portOpen(port) {
  return new Promise((res) => {
    const s = createConnection({ port, host: "127.0.0.1" }, () => { s.end(); res(true); });
    s.on("error", () => res(false));
  });
}

const children = [];
if (await portOpen(8000)) {
  console.log("[api] port 8000 sudah aktif, memakai API yang sudah berjalan");
} else {
  console.log("[api] menjalankan API Python di http://127.0.0.1:8000");
  children.push(spawn(py, ["-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", "8000"],
    { cwd: path.join(root, "kb-assistant"), stdio: "inherit", shell: process.platform === "win32" }));
}
children.push(spawn("npx", ["next", "dev", ...process.argv.slice(2)], { cwd: root, stdio: "inherit", shell: process.platform === "win32" }));

const stop = () => { for (const c of children) c.kill(); process.exit(); };
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
for (const c of children) c.on("exit", (code) => { if (code) console.log(`[dev] proses berhenti (kode ${code})`); });
