"use client";

import { Icon } from "@/components/Icon";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import Link from "next/link";
import { BackupPanel, IndexPanel } from "@/components/DataPanels";
import { AdminLogin, Alert, ApiDown, PageHeader, toast, useAdmin } from "@/components/ui";

type Provider = { key: string; name: string; models: string[]; needs_key: boolean; signup: string; env_key: string; env_set: boolean; configured: boolean };
type Cfg = { provider: string; model: string; temperature: number; top_k: number; threshold: number; review_months: number; custom_base_url: string; saved_keys: string[]; default_password: boolean };

export default function SettingsPage() {
  const admin = useAdmin();
  const [provs, setProvs] = useState<Provider[]>([]);
  const [cfg, setCfg] = useState<Cfg | null>(null);
  const [key, setKey] = useState("");
  const [test, setTest] = useState<{ ok: boolean; message: string; latency_ms: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const load = () => api.get<{ config: Cfg; providers: Provider[] }>("/settings").then((r) => { setCfg(r.config); setProvs(r.providers); }).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  if (err) return <ApiDown message={err} />;
  if (!cfg) return <div className="skeleton h-96" />;
  const p = provs.find((x) => x.key === cfg.provider) ?? provs[0];
  const set = <K extends keyof Cfg>(k: K, v: Cfg[K]) => setCfg({ ...cfg, [k]: v });

  async function runTest() {
    setBusy(true); setTest(null);
    try { setTest(await api.post("/settings/test", { provider: cfg!.provider, model: cfg!.model, api_key: key, custom_base_url: cfg!.custom_base_url })); }
    catch (e) { setTest({ ok: false, message: (e as Error).message, latency_ms: 0 }); }
    setBusy(false);
  }
  async function save() {
    try {
      await api.put("/settings", { ...cfg, api_key: key });
      setKey(""); toast("Pengaturan disimpan"); load();
    } catch (e) { toast((e as Error).message, "err"); }
  }

  return (
    <>
      <div className="max-w-3xl">
      <PageHeader title="Pengaturan" />
      {cfg.default_password && <div className="mb-4"><Alert kind="warn">Password admin masih default (<code>admin123</code>). Ganti sebelum aplikasi dipakai publik.</Alert></div>}
      <div className="grid gap-5">
        <section className="card p-5">
          <h2 className="mb-4 font-medium">Model AI</h2>
          <div className="grid gap-4">
            <div>
              <label className="label">Provider</label>
              <select className="select" value={cfg.provider} onChange={(e) => { const np = provs.find((x) => x.key === e.target.value)!; setCfg({ ...cfg, provider: np.key, model: np.models[0] ?? "" }); setTest(null); }}>
                {provs.map((x) => <option key={x.key} value={x.key}>{x.name}{x.configured ? " (siap)" : ""}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Model</label>
              <input className="input" list="models" value={cfg.model} onChange={(e) => set("model", e.target.value)} placeholder="Pilih atau ketik nama model" />
              <datalist id="models">{p?.models.map((m) => <option key={m} value={m} />)}</datalist>
            </div>
            {cfg.provider === "custom" && (
              <div><label className="label">Base URL (OpenAI-compatible)</label>
                <input className="input" value={cfg.custom_base_url} onChange={(e) => set("custom_base_url", e.target.value)} placeholder="https://router.huggingface.co/v1" /></div>
            )}
            {p && p.key !== "ollama" && (
              p.env_set ? <Alert kind="ok">API key dibaca dari <code>.env</code> / environment <code>{p.env_key}</code>.</Alert> : (
                <div>
                  <label className="label">API key</label>
                  <input className="input" type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder={cfg.saved_keys.includes(p.key) ? "•••••• (tersimpan)" : "Tempel API key"} />
                  {p.signup && <p className="mt-1 text-xs text-muted">Belum punya? Daftar gratis: <a className="text-blue-600 hover:underline" href={p.signup} target="_blank" rel="noreferrer">{p.signup}</a></p>}
                </div>
              )
            )}
            <div className="flex flex-wrap items-center gap-2">
              <button className="btn" disabled={busy} onClick={runTest}>{busy ? "Menghubungi…" : <><Icon name="plug" /> Test koneksi</>}</button>
              {test && <span className={`text-sm ${test.ok ? "text-[var(--green)]" : "text-[var(--red)]"}`}><Icon name={test.ok ? "check" : "x"} className="-mt-0.5 mr-1" />{test.message}{test.latency_ms ? ` · ${test.latency_ms} ms` : ""}</span>}
            </div>
          </div>
        </section>

        <details className="card h-fit p-5">
          <summary className="cursor-pointer font-medium">Lanjutan</summary>
          <div className="mt-4 grid gap-5">
            <Slider label="Temperature" min={0} max={1} step={0.05} value={cfg.temperature} onChange={(v) => set("temperature", v)} hint="Rendah = jawaban lebih konsisten dan faktual." />
            <Slider label="Top-k potongan" min={1} max={15} step={1} value={cfg.top_k} onChange={(v) => set("top_k", v)} />
            <Slider label="Ambang keyakinan" min={0} max={0.6} step={0.01} value={cfg.threshold} onChange={(v) => set("threshold", v)} hint="Skor minimal agar pertanyaan dianggap ada di knowledge base. Default 0,14." />
            <Slider label="Periode tinjauan (bulan)" min={1} max={36} step={1} value={cfg.review_months} onChange={(v) => set("review_months", v)} />
          </div>
        </details>
      </div>

      <div className="mt-5">
        {!admin ? <AdminLogin note="Login admin untuk menyimpan pengaturan." /> : (
          <div className="grid gap-5">
            <div className="card flex flex-col gap-3 p-5">
              <button className="btn btn-primary w-fit" onClick={save}><Icon name="save" /> Simpan pengaturan</button>
              {cfg.saved_keys.length > 0 && (
                <div className="text-sm">
                  <div className="label">API key tersimpan di config lokal</div>
                  <div className="flex flex-wrap gap-2">
                    {cfg.saved_keys.map((k) => (
                      <button key={k} className="btn btn-sm btn-danger" onClick={async () => { await api.put("/settings", { remove_keys: [k] }); toast("API key dihapus"); load(); }}>Hapus key {k}</button>
                    ))}
                  </div>
                </div>
              )}
            </div>
            <PasswordForm />
          </div>
        )}
      </div>

      {admin && (
        <details className="card mt-5 p-5">
          <summary className="cursor-pointer font-medium">Data & sistem</summary>
          <div className="mt-4 grid gap-5">
            <IndexPanel />
            <BackupPanel onDone={load} />
            <Link href="/health" className="text-sm text-blue-600 hover:underline">Cek kesehatan sistem & evaluasi pencarian</Link>
          </div>
        </details>
      )}
      </div>
    </>
  );
}

function Slider({ label, min, max, step, value, onChange, hint }: { label: string; min: number; max: number; step: number; value: number; onChange: (v: number) => void; hint?: string }) {
  return (
    <div>
      <div className="flex justify-between"><span className="label">{label}</span><span className="text-sm font-medium text-blue-600">{value}</span></div>
      <input type="range" className="w-full accent-[var(--blue-400)]" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}

function PasswordForm() {
  const [f, setF] = useState({ old: "", new: "", new2: "" });
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (f.new !== f.new2) return toast("Konfirmasi password tidak cocok", "err");
    try { const r = await api.post<{ message: string }>("/auth/password", { old: f.old, new: f.new }); toast(r.message); setF({ old: "", new: "", new2: "" }); }
    catch (e) { toast((e as Error).message, "err"); }
  }
  return (
    <form className="card grid gap-3 p-5" onSubmit={submit}>
      <div className="font-medium">Ganti password admin</div>
      <input className="input" type="password" placeholder="Password lama" value={f.old} onChange={(e) => setF({ ...f, old: e.target.value })} />
      <input className="input" type="password" placeholder="Password baru (min. 8 karakter)" value={f.new} onChange={(e) => setF({ ...f, new: e.target.value })} />
      <input className="input" type="password" placeholder="Ulangi password baru" value={f.new2} onChange={(e) => setF({ ...f, new2: e.target.value })} />
      <button className="btn w-fit" disabled={!f.old || !f.new}>Ganti password</button>
    </form>
  );
}
