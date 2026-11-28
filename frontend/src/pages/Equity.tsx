import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { Card, ErrorBox, PageHeader, SkeletonRows } from "../components/ui";
import { api } from "../lib/api";
import { pct } from "../lib/util";

const DIM: Record<string, string> = { gender: "Gender", race: "Race", age_band: "Age band" };

export default function Equity() {
  const q = useQuery({ queryKey: ["equity"], queryFn: () => api("/analytics/equity") });
  if (q.isLoading) return <div className="card"><SkeletonRows /></div>;
  if (q.error) return <ErrorBox error={q.error} />;
  const d = q.data;
  const gaps = Object.entries(d.groups).flatMap(([dim, rows]: any) => rows.filter((r: any) => r.flags.length).map((r: any) => ({ dim, ...r })));
  return (
    <>
      <PageHeader title="Equity & fairness" sub="Are risk flags and interventions reaching every group fairly? Gaps are flagged automatically." />
      <Card title="Flagged gaps" className="mb-4">
        {gaps.length === 0 ? <p className="text-sm text-emerald-600">No gaps above thresholds (coverage gap &gt; 10 pts, or high-risk rate &gt; 1.25x overall).</p> : (
          <ul className="space-y-1 text-sm">{gaps.map((g: any) => <li key={g.dim + g.group} className="flex items-center gap-2"><AlertTriangle className="h-4 w-4 text-amber-600" /><b>{DIM[g.dim]}: {g.group}</b> - {g.flags.join(", ")}</li>)}</ul>
        )}
        <p className="mt-2 text-xs text-slate-500">Overall: high-risk rate {pct(d.overall.high_risk_rate, 1)}, intervention coverage of at-risk patients {pct(d.overall.coverage)}.</p>
      </Card>
      <div className="grid gap-4 lg:grid-cols-3">
        {Object.entries(d.groups).map(([dim, rows]: any) => (
          <Card key={dim} title={`By ${DIM[dim]}`}>
            <table className="w-full"><thead><tr><th className="th">Group</th><th className="th">n</th><th className="th">High-risk</th><th className="th">Coverage</th></tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{rows.map((r: any) => (
                <tr key={r.group} className={r.flags.length ? "bg-amber-50 dark:bg-amber-950/30" : ""}><td className="td">{r.group}</td><td className="td">{r.n}</td><td className="td">{pct(r.high_risk_rate, 1)}</td><td className="td">{pct(r.coverage)}</td></tr>
              ))}</tbody></table>
          </Card>
        ))}
      </div>
      <Card title="Model fairness audit (held-out test set)" className="mt-4">
        <div className="grid gap-4 lg:grid-cols-3">
          {Object.entries(d.model_fairness || {}).map(([dim, rows]: any) => (
            <div key={dim}><h4 className="mb-1 text-sm font-semibold">{DIM[dim] || dim}</h4>
              <table className="w-full"><thead><tr><th className="th">Group</th><th className="th">AUROC</th><th className="th">Recall</th><th className="th">FPR</th></tr></thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{rows.map((r: any) => <tr key={r.group}><td className="td">{r.group}</td><td className="td">{r.auroc ?? "-"}</td><td className="td">{r.recall_at_medium ?? "-"}</td><td className="td">{r.false_positive_rate ?? "-"}</td></tr>)}</tbody></table></div>
          ))}
        </div>
        <p className="mt-2 text-xs text-slate-500">Recall / FPR are measured at the Medium-risk threshold. Large differences between groups indicate the model may under- or over-flag them.</p>
      </Card>
    </>
  );
}
