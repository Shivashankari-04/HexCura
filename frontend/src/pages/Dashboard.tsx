import { useMutation, useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";
import { Card, Empty, ErrorBox, PageHeader, Skeleton, Stat, TierBadge } from "../components/ui";
import { api } from "../lib/api";
import { RESOURCE_LABEL, TIER_COLOR, featureLabel, pct } from "../lib/util";

const LINES = ["#0d9488", "#e11d48", "#f59e0b", "#6366f1", "#0ea5e9", "#84cc16"];

export default function Dashboard() {
  const [dept, setDept] = useState("");
  const [range, setRange] = useState(12);
  const [capacity, setCapacity] = useState<Record<string, number>>({});
  const depts = useQuery({ queryKey: ["depts"], queryFn: () => api<string[]>("/departments") });
  const kpis = useQuery({ queryKey: ["kpis", dept], queryFn: () => api(`/analytics/kpis${dept ? `?department=${encodeURIComponent(dept)}` : ""}`) });
  const trends = useQuery({ queryKey: ["trends", range], queryFn: () => api(`/analytics/trends?months=${range}`) });
  const drivers = useQuery({ queryKey: ["drivers"], queryFn: () => api("/analytics/drivers?tier=High") });
  const plan = useMutation({ mutationFn: (cap: Record<string, number>) => api("/plan/optimize", { body: { capacity: cap, department: dept || null } }) });
  useEffect(() => { plan.mutate(capacity); /* eslint-disable-next-line */ }, [dept]);

  const trendData = useMemo(() => {
    if (!trends.data) return [];
    const names: string[] = trends.data.departments.map((d: any) => d.department).filter((d: string) => !dept || d === dept);
    return trends.data.months.map((m: string) => {
      const row: any = { month: m };
      names.forEach((n) => {
        const s = trends.data.series.find((x: any) => x.month === m && x.department === n);
        row[n] = s ? +(s.rate * 100).toFixed(1) : null;
      });
      return row;
    });
  }, [trends.data, dept]);
  const trendNames: string[] = trendData.length ? Object.keys(trendData[0]).filter((k) => k !== "month") : [];
  const tierData = kpis.data ? Object.entries(kpis.data.tier_distribution).map(([name, value]) => ({ name, value })) : [];
  const k = kpis.data;

  return (
    <>
      <PageHeader title="Dashboard" sub="Readmission risk across the discharge window (last 30 days + upcoming)" action={
        <div className="flex gap-2">
          <select className="input w-auto" value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Department">
            <option value="">All departments</option>
            {depts.data?.map((d) => <option key={d}>{d}</option>)}
          </select>
          <select className="input w-auto" value={range} onChange={(e) => setRange(+e.target.value)} aria-label="Date range">
            {[3, 6, 12, 24].map((m) => <option key={m} value={m}>Last {m} months</option>)}
          </select>
        </div>
      } />
      {kpis.error && <ErrorBox error={kpis.error} />}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
        {!k ? Array.from({ length: 7 }).map((_, i) => <Skeleton key={i} className="h-24" />) : (
          <>
            <Stat label="In window" value={k.patients_in_window} />
            <Stat label="At risk" value={k.at_risk} hint="High + Medium" tone="warn" />
            <Stat label="High risk" value={k.high_risk} tone="bad" />
            <Link to="/reviews"><Stat label="Pending reviews" value={k.pending_reviews} hint="Needs clinician" tone={k.pending_reviews ? "warn" : "good"} /></Link>
            <Link to="/followups"><Stat label="Overdue follow-ups" value={k.overdue_followups} tone={k.overdue_followups ? "bad" : "good"} /></Link>
            <Stat label="Early warnings" value={k.early_warnings} hint="Risk rising" tone={k.early_warnings ? "warn" : undefined} />
            <Link to="/capacity"><Stat label="Bed-days saved" value={k.bed_days_saved} hint="est., 30% effective" tone="good" /></Link>
          </>
        )}
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card title="Readmission rate by department (%)" className="lg:col-span-2">
          {trends.isLoading ? <Skeleton className="h-64" /> : trendData.length === 0 ? <Empty title="No discharge history" hint="Run the seed script to load demo data." /> : (
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={trendData}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="month" fontSize={11} /><YAxis fontSize={11} unit="%" />
                <Tooltip /><Legend />
                {trendNames.map((n, i) => <Line key={n} type="monotone" dataKey={n} stroke={LINES[i % LINES.length]} strokeWidth={2} dot={false} connectNulls />)}
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>
        <Card title="Risk tier distribution">
          {!k ? <Skeleton className="h-64" /> : (
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie data={tierData} dataKey="value" nameKey="name" innerRadius={60} outerRadius={95} paddingAngle={2}>
                  {tierData.map((d: any) => <Cell key={d.name} fill={TIER_COLOR[d.name]} />)}
                </Pie>
                <Tooltip /><Legend />
              </PieChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Top drivers among High-risk patients">
          {drivers.isLoading ? <Skeleton className="h-64" /> : !drivers.data?.length ? <Empty title="No High-risk patients yet" /> : (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart layout="vertical" data={drivers.data.map((d: any) => ({ name: featureLabel(d.feature), patients: d.patients }))} margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis type="number" fontSize={11} /><YAxis type="category" dataKey="name" fontSize={11} width={120} />
                <Tooltip /><Bar dataKey="patients" fill="#0d9488" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card title={<span className="flex items-center gap-1.5"><Sparkles className="h-4 w-4 text-brand-600" /> Today's best plan</span>} action={<Link className="text-xs text-brand-600 hover:underline" to="/capacity">Capacity &amp; ROI</Link>}>
          <details className="mb-3 text-sm">
            <summary className="cursor-pointer text-slate-500">Team capacity today (per resource)</summary>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
              {Object.entries(RESOURCE_LABEL).map(([key, label]) => (
                <label key={key} className="text-xs">{label}
                  <input type="number" min={0} className="input mt-0.5" value={capacity[key] ?? plan.data?.capacity?.[key] ?? ""} onChange={(e) => setCapacity({ ...capacity, [key]: +e.target.value })} />
                </label>
              ))}
            </div>
            <button className="btn btn-primary mt-2" onClick={() => plan.mutate(capacity)}>Re-optimise</button>
          </details>
          {plan.isPending && !plan.data ? <Skeleton className="h-48" /> : plan.error ? <ErrorBox error={plan.error} /> : !plan.data?.items?.length ? <Empty title="Nothing to schedule" hint="No open interventions for the current filter." /> : (
            <>
              <p className="mb-2 text-sm"><b>{plan.data.count}</b> actions, <b>{plan.data.expected_readmissions_avoided}</b> expected readmissions avoided, <b>{Math.round(plan.data.staff_minutes / 60)}h</b> staff time.</p>
              <ul className="max-h-56 divide-y divide-slate-100 overflow-auto dark:divide-slate-800">
                {plan.data.items.slice(0, 12).map((i: any) => (
                  <li key={i.intervention_id} className="flex items-center justify-between gap-2 py-1.5 text-sm">
                    <Link to={`/patients/${i.patient_id}`} className="min-w-0 truncate hover:underline">
                      <b>{i.type}</b> <span className="text-slate-500">- {i.name}</span>
                    </Link>
                    <span className="flex shrink-0 items-center gap-1.5">
                      {i.needs_clinician_review && <span className="badge bg-amber-100 text-amber-800" title="Awaiting clinician approval">review</span>}
                      <TierBadge tier={i.tier} /><span className="w-10 text-right text-xs text-emerald-600">-{pct(i.expected_reduction, 1)}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>
      </div>
    </>
  );
}
