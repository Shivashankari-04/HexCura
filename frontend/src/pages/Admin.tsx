import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Upload } from "lucide-react";
import { useRef } from "react";
import { Card, PageHeader } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";

export default function Admin() {
  const { user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const file = useRef<HTMLInputElement>(null);
  const health = useQuery({ queryKey: ["health"], queryFn: () => api("/health"), refetchInterval: 15000 });
  const reset = useMutation({
    mutationFn: () => api("/admin/reset-demo", { method: "POST" }),
    onSuccess: (r) => { toast(`Demo reset: ${r.patients} patients, ${r.pending_reviews} reviews pending`); qc.invalidateQueries(); },
    onError: (e: any) => toast(e.message, "err"),
  });
  const upload = useMutation({
    mutationFn: (f: File) => { const form = new FormData(); form.append("file", f); return api("/patients/ingest/csv", { form }); },
    onSuccess: (r) => { toast(`Ingested ${r.created} patients (${r.failed} failed)`); qc.invalidateQueries(); },
    onError: (e: any) => toast(e.message, "err"),
  });
  return (
    <>
      <PageHeader title="Admin" sub="System health, data ingestion and demo controls." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="System health">
          <ul className="space-y-1 text-sm">{Object.entries(health.data || {}).map(([k, v]) => <li key={k} className="flex justify-between"><span className="capitalize">{k}</span><span className={v === "ok" ? "font-medium text-emerald-600" : "font-medium text-rose-600"}>{String(v)}</span></li>)}</ul>
        </Card>
        <Card title="Ingest patients (CSV)">
          <p className="mb-2 text-sm text-slate-500">Accepts UCI Diabetes 130 columns (age, time_in_hospital, number_inpatient, diag_1, A1Cresult, insulin, ...) - up to 500 rows per upload. Each patient is validated, stored, scored and routed to the worklist.</p>
          <input ref={file} type="file" accept=".csv" className="hidden" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />
          <button className="btn" onClick={() => file.current?.click()} disabled={upload.isPending}><Upload className="h-4 w-4" /> {upload.isPending ? "Scoring..." : "Choose CSV"}</button>
        </Card>
        <Card title="Demo data">
          <p className="mb-2 text-sm text-slate-500">Wipes patients, reviews, follow-ups and the audit log, then reseeds scored demo data. Takes about a minute.</p>
          <button className="btn btn-danger" disabled={user?.role !== "admin" || reset.isPending} onClick={() => confirm("Reset all demo data?") && reset.mutate()}><RefreshCw className="h-4 w-4" /> {reset.isPending ? "Resetting..." : "Reset demo"}</button>
          {user?.role !== "admin" && <p className="mt-2 text-xs text-slate-500">Sign in as admin@demo to enable.</p>}
        </Card>
        <Card title="API docs"><a className="text-brand-600 hover:underline" href={`${import.meta.env.VITE_API_URL || "http://localhost:8000"}/docs`} target="_blank" rel="noreferrer">Open OpenAPI / Swagger UI</a></Card>
      </div>
    </>
  );
}
