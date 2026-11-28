import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorBox, PageHeader, Skeleton, Stat } from "../components/ui";
import { api } from "../lib/api";
import { fmtDateTime, pct } from "../lib/util";

export default function ModelCard() {
  const q = useQuery({ queryKey: ["model-card"], queryFn: () => api("/model/card") });
  if (q.isLoading) return <Skeleton className="h-96" />;
  if (q.error) return <ErrorBox error={q.error} />;
  const c = q.data, m = c.metrics;
  return (
    <>
      <PageHeader title="Model card" sub={`${c.version} - trained ${fmtDateTime(c.trained_at)} - ${c.dataset}`} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label="Selected model" value={m.selected === "xgb" ? "XGBoost" : "Logistic reg."} hint="+ sigmoid calibration" />
        <Stat label="AUROC" value={m.auroc} tone="good" /><Stat label="PR-AUC" value={m.pr_auc} hint={`base rate ${pct(m.base_rate, 1)}`} />
        <Stat label="Brier score" value={m.brier} hint="lower is better" /><Stat label="Tier cut-offs" value={`${pct(c.thresholds.medium, 0)} / ${pct(c.thresholds.high, 0)}`} hint="Medium / High" />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Model comparison (test set)">
          <table className="w-full"><thead><tr><th className="th">Model</th><th className="th">AUROC</th><th className="th">PR-AUC</th></tr></thead>
            <tbody>{Object.entries(m.comparison).map(([k, v]: any) => <tr key={k} className={k === m.selected ? "font-semibold" : ""}><td className="td">{k}{k === m.selected && " (selected)"}</td><td className="td">{v.auroc.toFixed(3)}</td><td className="td">{v.pr_auc.toFixed(3)}</td></tr>)}</tbody></table>
          <p className="mt-3 text-sm text-slate-600 dark:text-slate-300"><b>Intended use:</b> {c.intended_use}</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-600 dark:text-slate-300">{c.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul>
        </Card>
        <Card title="Calibration (predicted vs observed)">
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={m.calibration}><CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
              <XAxis dataKey="predicted" fontSize={11} tickFormatter={(v) => pct(v)} /><YAxis fontSize={11} tickFormatter={(v) => pct(v)} /><Tooltip formatter={(v: any) => pct(v, 1)} /><Legend />
              <Line dataKey="observed" stroke="#0d9488" strokeWidth={2} /><Line dataKey="predicted" stroke="#94a3b8" strokeDasharray="4 4" dot={false} name="perfect" /></LineChart>
          </ResponsiveContainer>
        </Card>
      </div>
      <Card title={`Features (${c.features.length})`} className="mt-4"><div className="flex flex-wrap gap-1.5">{c.features.map((f: string) => <span key={f} className="badge bg-slate-100 dark:bg-slate-800">{f}</span>)}</div></Card>
    </>
  );
}
