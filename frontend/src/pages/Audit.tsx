import { useQuery } from "@tanstack/react-query";
import { Download, ShieldCheck, ShieldX } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Empty, ErrorBox, PageHeader, SkeletonRows } from "../components/ui";
import { API, api, getToken } from "../lib/api";
import { fmtDateTime } from "../lib/util";

export default function Audit() {
  const [action, setAction] = useState("");
  const q = useQuery({ queryKey: ["audit", action], queryFn: () => api(`/audit?limit=300${action ? `&action=${action}` : ""}`) });
  return (
    <>
      <PageHeader title="Audit trail" sub="Append-only, hash-chained record of every AI flag and clinician decision." action={
        <div className="flex items-center gap-2">
          {q.data && (q.data.chain_valid ? <span className="badge bg-emerald-100 text-emerald-700"><ShieldCheck className="mr-1 h-3.5 w-3.5" /> Chain verified</span> : <span className="badge bg-rose-100 text-rose-700"><ShieldX className="mr-1 h-3.5 w-3.5" /> Chain broken</span>)}
          <select className="input w-auto" value={action} onChange={(e) => setAction(e.target.value)} aria-label="Action filter">
            <option value="">All actions</option>
            {["AI_FLAG_HIGH_RISK", "CLINICIAN_APPROVE", "CLINICIAN_MODIFY", "CLINICIAN_REJECT", "INTERVENTION_STATUS", "FOLLOWUP_UPDATE", "CLINICAL_UPDATE"].map((a) => <option key={a}>{a}</option>)}
          </select>
          <a className="btn" href={`${API}/audit/export?token=${getToken()}`}><Download className="h-4 w-4" /> Export CSV</a>
        </div>
      } />
      <div className="card overflow-x-auto">
        {q.isLoading ? <SkeletonRows rows={8} /> : q.error ? <div className="p-4"><ErrorBox error={q.error} /></div> : !q.data.items.length ? <Empty title="No audit entries" /> : (
          <table className="w-full min-w-[800px]"><thead className="border-b border-slate-200 dark:border-slate-800"><tr>{["When", "Actor", "Action", "Entity", "Detail", "Hash"].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{q.data.items.map((r: any) => (
              <tr key={r.id}><td className="td whitespace-nowrap">{fmtDateTime(r.ts)}</td><td className="td">{r.actor}</td><td className="td"><span className="badge bg-slate-100 dark:bg-slate-800">{r.action}</span></td>
                <td className="td">{r.entity === "patient" && r.entity_id ? <Link className="hover:underline" to={`/patients/${r.entity_id}`}>patient #{r.entity_id}</Link> : `${r.entity} ${r.entity_id ?? ""}`}</td>
                <td className="td max-w-sm truncate text-xs text-slate-500" title={JSON.stringify(r.detail)}>{r.detail?.comment || JSON.stringify(r.detail).slice(0, 90)}</td><td className="td font-mono text-xs text-slate-400">{r.hash}</td></tr>
            ))}</tbody></table>
        )}
      </div>
    </>
  );
}
