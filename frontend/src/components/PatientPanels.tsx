import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, Printer, Send, Volume2 } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../lib/api";
import { useToast } from "../lib/toast";
import { featureLabel, fmtDateTime, pct } from "../lib/util";
import { Card, Empty, ErrorBox, Skeleton, StatusBadge, TierBadge } from "./ui";

/* ---------- SHAP drivers ---------- */
export function DriversPanel({ patientId }: { patientId: number }) {
  const q = useQuery({ queryKey: ["explain", patientId], queryFn: () => api(`/patients/${patientId}/explanation`) });
  if (q.isLoading) return <Skeleton className="h-64" />;
  if (q.error) return <ErrorBox error={q.error} />;
  const d = q.data;
  const data = d.drivers.map((x: any) => ({ name: featureLabel(x.feature), v: x.contribution, up: x.direction === "up" }));
  return (
    <div>
      <p className="mb-2 text-sm text-slate-600 dark:text-slate-300">{d.summary}</p>
      <ResponsiveContainer width="100%" height={Math.max(180, data.length * 34)}>
        <BarChart layout="vertical" data={data} margin={{ left: 20, right: 20 }}>
          <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
          <XAxis type="number" fontSize={11} /><YAxis type="category" dataKey="name" width={120} fontSize={11} />
          <ReferenceLine x={0} stroke="#94a3b8" /><Tooltip formatter={(v: any) => [Number(v).toFixed(3), "Impact on risk"]} />
          <Bar dataKey="v" radius={3}>{data.map((x: any, i: number) => <Cell key={i} fill={x.up ? "#e11d48" : "#10b981"} />)}</Bar>
        </BarChart>
      </ResponsiveContainer>
      <ul className="mt-2 space-y-1 text-sm">
        {d.drivers.map((x: any) => <li key={x.feature} className="flex gap-2"><span className={x.direction === "up" ? "text-rose-600" : "text-emerald-600"}>{x.direction === "up" ? "▲" : "▼"}</span>{x.text}</li>)}
      </ul>
      <p className="mt-3 text-xs text-slate-500">Model {d.model_version} - confidence range {pct(d.confidence_interval[0])} to {pct(d.confidence_interval[1])}. {d.ci_note}</p>
    </div>
  );
}

/* ---------- Interventions with review gate ---------- */
const NEXT: Record<string, string[]> = { suggested: ["planned", "cancelled"], planned: ["active", "cancelled"], active: ["completed", "cancelled"], completed: [], cancelled: ["planned"] };

export function InterventionsPanel({ patient }: { patient: any }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [cat, setCat] = useState("");
  const catalog = useQuery({ queryKey: ["catalog"], queryFn: () => api("/catalog") });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["patient", patient.id] }); qc.invalidateQueries({ queryKey: ["explain", patient.id] }); };
  const setStatus = useMutation({
    mutationFn: ({ id, status }: any) => api(`/interventions/${id}`, { method: "PATCH", body: { status } }),
    onSuccess: refresh, onError: (e: any) => toast(e.message, "err"),
  });
  const add = useMutation({
    mutationFn: () => api(`/patients/${patient.id}/interventions`, { body: { catalog_id: +cat, status: "planned" } }),
    onSuccess: () => { toast("Intervention added"); setCat(""); refresh(); }, onError: (e: any) => toast(e.message, "err"),
  });
  const locked = patient.tier === "High" && !["approved", "modified"].includes(patient.review_status);
  return (
    <div className="space-y-3">
      {locked && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200">
          <Lock className="mt-0.5 h-4 w-4 shrink-0" />
          <span><b>Locked:</b> this High-risk flag is <b>{patient.review_status.replace("_", " ")}</b>. Interventions can be planned but cannot go active until a clinician approves.</span>
        </div>
      )}
      {patient.interventions.length === 0 ? <Empty title="No interventions" hint="Low-risk patients get no auto-recommendations." /> : (
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {patient.interventions.map((i: any) => (
            <li key={i.id} className="py-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0"><b className="text-sm">{i.type}</b> <StatusBadge status={i.status} />
                  <div className="text-xs text-slate-500">Why: {i.rationale} - owner: {i.owner_role} - expected -{pct(i.expected_risk_reduction)}</div></div>
                <div className="flex gap-1">
                  {NEXT[i.status].map((s) => (
                    <button key={s} className="btn" disabled={setStatus.isPending || (locked && s === "active")} title={locked && s === "active" ? "Requires clinician approval" : ""} onClick={() => setStatus.mutate({ id: i.id, status: s })}>
                      {locked && s === "active" && <Lock className="h-3 w-3" />} {s === "cancelled" ? "Cancel" : `Mark ${s}`}
                    </button>
                  ))}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <select className="input" value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Add intervention">
          <option value="">Add from catalogue...</option>
          {catalog.data?.map((c: any) => <option key={c.id} value={c.id}>{c.type} (-{pct(c.expected_risk_reduction)})</option>)}
        </select>
        <button className="btn btn-primary" disabled={!cat || add.isPending} onClick={() => add.mutate()}>Add</button>
      </div>
    </div>
  );
}

/* ---------- What-if simulator ---------- */
export function WhatIfPanel({ patient }: { patient: any }) {
  const [sel, setSel] = useState<number[]>([]);
  const [ov, setOv] = useState<Record<string, any>>({});
  const run = useMutation({ mutationFn: () => api(`/patients/${patient.id}/whatif`, { body: { catalog_ids: sel, overrides: Object.keys(ov).length ? ov : null } }) });
  const c = patient.clinical;
  useEffect(() => { const t = setTimeout(() => run.mutate(), 250); return () => clearTimeout(t); /* eslint-disable-next-line */ }, [sel, ov]);
  const r = run.data;
  const toggle = (id: number) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <div className="space-y-4">
        <div>
          <h4 className="mb-1 text-sm font-semibold">Toggle interventions</h4>
          {patient.interventions.filter((i: any) => i.catalog_id && i.status !== "cancelled").map((i: any) => (
            <label key={i.id} className="flex items-center gap-2 py-1 text-sm"><input type="checkbox" checked={sel.includes(i.catalog_id)} onChange={() => toggle(i.catalog_id)} /> {i.type} <span className="text-xs text-slate-500">(-{pct(i.expected_risk_reduction)})</span></label>
          ))}
        </div>
        <div>
          <h4 className="mb-1 text-sm font-semibold">Or edit clinical inputs</h4>
          <label className="block text-sm">Medications: <b>{ov.num_medications ?? c.num_medications}</b>
            <input type="range" min={1} max={60} className="w-full" value={ov.num_medications ?? c.num_medications} onChange={(e) => setOv({ ...ov, num_medications: +e.target.value })} /></label>
          <label className="block text-sm">Length of stay (days): <b>{ov.time_in_hospital ?? c.time_in_hospital}</b>
            <input type="range" min={1} max={14} className="w-full" value={ov.time_in_hospital ?? c.time_in_hospital} onChange={(e) => setOv({ ...ov, time_in_hospital: +e.target.value })} /></label>
          <label className="block text-sm">A1C
            <select className="input mt-1" value={ov.a1c_result ?? c.a1c_result} onChange={(e) => setOv({ ...ov, a1c_result: e.target.value })}>{["None", "Norm", ">7", ">8"].map((x) => <option key={x}>{x}</option>)}</select></label>
          <button className="btn mt-2" onClick={() => { setOv({}); setSel([]); }}>Reset</button>
        </div>
      </div>
      <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-800/50">
        {!r ? <Skeleton className="h-40" /> : (
          <>
            <div className="flex items-end justify-between">
              <div><p className="text-xs uppercase text-slate-500">Today</p><p className="text-3xl font-bold">{pct(r.baseline.score, 1)}</p><TierBadge tier={r.baseline.tier} /></div>
              <div className="text-right"><p className="text-xs uppercase text-slate-500">With changes</p><p className="text-3xl font-bold text-emerald-600">{pct(r.after_interventions.score, 1)}</p><TierBadge tier={r.after_interventions.tier} /></div>
            </div>
            <div className="mt-4 h-3 overflow-hidden rounded bg-slate-200 dark:bg-slate-700"><div className="h-3 bg-emerald-500 transition-all" style={{ width: `${Math.max(0, 100 - (r.relative_drop_pct || 0))}%` }} /></div>
            <p className="mt-2 text-sm">Risk drop: <b className="text-emerald-600">{pct(r.absolute_drop, 1)} points ({r.relative_drop_pct}% relative)</b></p>
            {r.applied.map((a: any) => <p key={a.catalog_id} className="text-xs text-slate-500">- {a.type}: -{pct(a.relative_reduction, 1)} relative</p>)}
            <p className="mt-3 text-xs text-slate-500">{r.note}</p>
          </>
        )}
      </div>
    </div>
  );
}

/* ---------- Clinical update (triggers early-warning logic) ---------- */
export function UpdatePanel({ patient }: { patient: any }) {
  const qc = useQueryClient();
  const toast = useToast();
  const c = patient.clinical;
  const [a1c, setA1c] = useState(c.a1c_result);
  const [meds, setMeds] = useState(c.num_medications);
  const [ins, setIns] = useState(c.insulin);
  const m = useMutation({
    mutationFn: () => api(`/patients/${patient.id}/clinical`, { method: "PATCH", body: { changes: { a1c_result: a1c, num_medications: meds, insulin: ins } } }),
    onSuccess: () => { toast("Update recorded and risk re-scored"); qc.invalidateQueries(); }, onError: (e: any) => toast(e.message, "err"),
  });
  return (
    <div className="flex flex-wrap items-end gap-2 text-sm">
      <label>A1C<select className="input mt-1" value={a1c} onChange={(e) => setA1c(e.target.value)}>{["None", "Norm", ">7", ">8"].map((x) => <option key={x}>{x}</option>)}</select></label>
      <label>Medications<input type="number" className="input mt-1 w-24" value={meds} min={0} onChange={(e) => setMeds(+e.target.value)} /></label>
      <label>Insulin<select className="input mt-1" value={ins} onChange={(e) => setIns(e.target.value)}>{["No", "Steady", "Up", "Down"].map((x) => <option key={x}>{x}</option>)}</select></label>
      <button className="btn btn-primary" onClick={() => m.mutate()} disabled={m.isPending}>Record update &amp; re-score</button>
    </div>
  );
}

/* ---------- Timeline ---------- */
export function Timeline({ items }: { items: any[] }) {
  const dot: Record<string, string> = { admit: "bg-sky-500", score: "bg-amber-500", audit: "bg-slate-400", review: "bg-emerald-500", discharge: "bg-brand-600" };
  return (
    <ol className="relative ml-2 border-l border-slate-200 dark:border-slate-700">
      {items.map((t, i) => (
        <li key={i} className="mb-3 ml-4">
          <span className={`absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full ${dot[t.kind] || "bg-slate-400"}`} />
          <p className="text-sm">{t.text}</p><p className="text-xs text-slate-500">{fmtDateTime(t.ts)}</p>
        </li>
      ))}
    </ol>
  );
}

/* ---------- Copilot ---------- */
const SUGGEST = ["Why is this patient high-risk?", "What should I do first?", "What follow-ups are due?", "Is the risk trending up?"];
export function CopilotPanel({ patientId }: { patientId: number }) {
  const [msgs, setMsgs] = useState<{ role: "me" | "ai"; text: string; cites?: string[]; src?: string }[]>([]);
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const m = useMutation({
    mutationFn: (question: string) => api("/copilot/chat", { body: { patient_id: patientId, question } }),
    onSuccess: (r) => setMsgs((s) => [...s, { role: "ai", text: r.answer, cites: r.cited_fields, src: r.source }]),
    onError: (e: any) => setMsgs((s) => [...s, { role: "ai", text: e.message }]),
  });
  useEffect(() => end.current?.scrollIntoView({ behavior: "smooth" }), [msgs]);
  const ask = (q: string) => { if (!q.trim()) return; setMsgs((s) => [...s, { role: "me", text: q }]); setText(""); m.mutate(q); };
  return (
    <div>
      <div className="mb-2 flex flex-wrap gap-1.5">{SUGGEST.map((s) => <button key={s} className="btn text-xs" onClick={() => ask(s)}>{s}</button>)}</div>
      <div className="h-72 space-y-2 overflow-auto rounded-lg bg-slate-50 p-3 dark:bg-slate-800/50" aria-live="polite">
        {msgs.length === 0 && <Empty title="Ask about this patient" hint="Answers come only from stored patient data and cite the fields used." />}
        {msgs.map((x, i) => (
          <div key={i} className={`flex ${x.role === "me" ? "justify-end" : ""}`}>
            <div className={`max-w-[85%] whitespace-pre-line rounded-xl px-3 py-2 text-sm ${x.role === "me" ? "bg-brand-600 text-white" : "card"}`}>
              {x.text}
              {x.cites && <div className="mt-1.5 flex flex-wrap gap-1">{x.cites.map((c) => <span key={c} className="badge bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">{c}</span>)}<span className="badge bg-slate-100 text-slate-500 dark:bg-slate-800">{x.src}</span></div>}
            </div>
          </div>
        ))}
        {m.isPending && <Skeleton className="h-8 w-40" />}
        <div ref={end} />
      </div>
      <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(text); }}>
        <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask the care copilot..." maxLength={500} />
        <button className="btn btn-primary" aria-label="Send"><Send className="h-4 w-4" /></button>
      </form>
      <p className="mt-1 text-xs text-slate-500">Grounded in stored data. It supports, and never replaces, clinician judgement.</p>
    </div>
  );
}

/* ---------- Discharge pack ---------- */
export function PackView({ pack }: { pack: any }) {
  const speak = () => {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(pack.sections.flatMap((s: any) => [s.heading, ...s.lines]).join(". "));
    u.lang = pack.tts_lang;
    speechSynthesis.speak(u);
  };
  return (
    <div className="print-area">
      {pack.warning && <p className="mb-2 rounded bg-amber-100 p-2 text-sm text-amber-900 no-print">{pack.warning}</p>}
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-4">
          {pack.sections.map((s: any, i: number) => (
            <section key={i}>
              <h3 className={i === 0 ? "text-xl font-bold" : "text-base font-semibold text-brand-700"}>{s.heading}</h3>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-[15px] leading-relaxed">{s.lines.map((l: string, j: number) => <li key={j}>{l}</li>)}</ul>
            </section>
          ))}
          <p className="text-xs text-slate-500">{pack.disclaimer}</p>
        </div>
        {pack.qr_url && <div className="shrink-0 text-center"><QRCodeSVG value={pack.qr_url} size={96} /><p className="mt-1 text-[10px] text-slate-500">Scan to open on phone</p></div>}
      </div>
      <div className="no-print mt-4 flex gap-2">
        <button className="btn" onClick={speak}><Volume2 className="h-4 w-4" /> Read aloud</button>
        <button className="btn" onClick={() => window.print()}><Printer className="h-4 w-4" /> Print / PDF</button>
      </div>
    </div>
  );
}

export function DischargePanel({ patient }: { patient: any }) {
  const [lang, setLang] = useState(patient.language || "en");
  const langs = useQuery({ queryKey: ["langs"], queryFn: () => api<Record<string, string>>("/languages") });
  const gen = useMutation({ mutationFn: (l: string) => api(`/patients/${patient.id}/discharge-summary`, { body: { language: l } }) });
  useEffect(() => { gen.mutate(lang); /* eslint-disable-next-line */ }, [lang]);
  return (
    <div>
      <div className="no-print mb-3 flex items-center gap-2"><label className="text-sm">Language</label>
        <select className="input w-auto" value={lang} onChange={(e) => setLang(e.target.value)}>{Object.entries(langs.data || { en: "English" }).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
      {gen.isPending && !gen.data ? <Skeleton className="h-48" /> : gen.error ? <ErrorBox error={gen.error} /> : gen.data && <PackView pack={gen.data} />}
    </div>
  );
}

export { Card };
