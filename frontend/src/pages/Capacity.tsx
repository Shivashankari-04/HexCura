import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, Empty, ErrorBox, PageHeader, Skeleton, Stat } from "../components/ui";
import { api } from "../lib/api";
import { money } from "../lib/util";

export default function Capacity() {
  const [eff, setEff] = useState(30);
  const [debounced, setDebounced] = useState(30);
  useEffect(() => { const t = setTimeout(() => setDebounced(eff), 200); return () => clearTimeout(t); }, [eff]);
  const q = useQuery({ queryKey: ["capacity", debounced], queryFn: () => api(`/analytics/capacity?effectiveness=${debounced / 100}`), placeholderData: (p: any) => p });
  const d = q.data;
  return (
    <>
      <PageHeader title="Bed-capacity & ROI impact" sub="What if our interventions work as well as we hope? Move the slider to see beds and money saved." />
      <Card className="mb-4">
        <label className="block text-sm font-medium">Intervention effectiveness: <b className="text-brand-700">{eff}%</b> of the catalogue's expected risk reduction is realised
          <input type="range" min={0} max={100} step={5} value={eff} onChange={(e) => setEff(+e.target.value)} className="mt-2 w-full" aria-label="Effectiveness" />
        </label>
      </Card>
      {q.error && <ErrorBox error={q.error} />}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        {!d ? Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-24" />) : <>
          <Stat label="Readmissions prevented" value={d.prevented_readmissions} tone="good" />
          <Stat label="Bed-days saved" value={d.bed_days_saved} tone="good" />
          <Stat label="Cost avoided" value={money(d.cost_avoided)} tone="good" />
          <Stat label="Programme cost" value={money(d.program_cost)} />
          <Stat label="ROI" value={d.roi ? `${d.roi}x` : "-"} hint={`net ${money(d.net_savings)}`} tone={d.roi && d.roi > 1 ? "good" : "warn"} />
        </>}
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Bed-days saved by department">
          {!d?.by_department.length ? <Empty title="No planned interventions yet" /> : (
            <ResponsiveContainer width="100%" height={280}><BarChart data={d.by_department}><CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} /><XAxis dataKey="department" fontSize={11} /><YAxis fontSize={11} /><Tooltip /><Bar dataKey="bed_days_saved" name="Bed-days" fill="#0d9488" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
          )}
        </Card>
        <Card title="ROI per department">
          {!d?.by_department.length ? <Empty title="No data" /> : (
            <table className="w-full"><thead><tr>{["Department", "Prevented", "Cost avoided", "Programme", "ROI"].map((h) => <th className="th" key={h}>{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{d.by_department.map((r: any) => (
                <tr key={r.department}><td className="td font-medium">{r.department}</td><td className="td">{r.prevented_readmissions}</td><td className="td">{money(r.cost_avoided)}</td><td className="td">{money(r.program_cost)}</td><td className="td font-semibold">{r.roi ? `${r.roi}x` : "-"}</td></tr>
              ))}</tbody></table>
          )}
        </Card>
      </div>
      {d && <p className="mt-3 text-xs text-slate-500">Assumptions: {money(d.assumptions.avg_readmission_cost)} per readmission, {money(d.assumptions.cost_per_bed_day)} per bed-day. Prevented = sum of patient risk x combined planned reduction x effectiveness. Planning estimate, not a forecast.</p>}
    </>
  );
}
