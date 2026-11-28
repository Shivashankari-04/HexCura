import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, ClipboardList, UserPlus } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Empty, ErrorBox, PageHeader, SkeletonRows, StatusBadge } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { dischargeLabel } from "../lib/util";

type SortKey = "days_to_discharge" | "name";

export default function Worklist() {
  const { user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [f, setF] = useState({ department: "", review_status: "", q: "" });
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "days_to_discharge", dir: 1 });
  const params = new URLSearchParams(Object.entries(f).filter(([, v]) => v) as any).toString();
  const depts = useQuery({ queryKey: ["depts"], queryFn: () => api<string[]>("/departments") });
  const wl = useQuery({ queryKey: ["worklist", params], queryFn: () => api(`/worklist?${params}&include_closed=true`) });
  const assign = useMutation({
    mutationFn: (id: number) => api(`/patients/${id}/assign`, { method: "PATCH", body: { assignee_id: user!.id } }),
    onSuccess: () => { toast("Assigned to you"); qc.invalidateQueries({ queryKey: ["worklist"] }); },
    onError: (e: any) => toast(e.message, "err"),
  });

  const items = useMemo(() => {
    const list = [...(wl.data?.items || [])];
    list.sort((a, b) => {
      if (sort.key === "name") return a.name.localeCompare(b.name) * sort.dir;
      return (a[sort.key] - b[sort.key]) * sort.dir;
    });
    return list;
  }, [wl.data, sort]);

  const th = (label: string, key?: SortKey) => (
    <th className="th" scope="col">
      {key ? (
        <button className="inline-flex items-center gap-1 hover:text-slate-700 dark:hover:text-slate-200 transition-colors"
          onClick={() => setSort({ key, dir: sort.key === key ? (-sort.dir as 1 | -1) : 1 })}>
          {label}
          {sort.key === key && (sort.dir === 1 ? <ArrowDown className="h-3 w-3" /> : <ArrowUp className="h-3 w-3" />)}
        </button>
      ) : label}
    </th>
  );

  return (
    <>
      <PageHeader title="Patient Worklist" sub="Review patient records and manage care intervention plans." />

      {/* Filters */}
      <div className="card mb-4 flex flex-wrap gap-2.5 p-4">
        <input className="input max-w-56" placeholder="Search name or MRN…" value={f.q}
          onChange={(e) => setF({ ...f, q: e.target.value })} aria-label="Search" />
        <select className="input w-auto" value={f.department}
          onChange={(e) => setF({ ...f, department: e.target.value })} aria-label="Department">
          <option value="">All departments</option>
          {depts.data?.map((d) => <option key={d}>{d}</option>)}
        </select>
        <select className="input w-auto" value={f.review_status}
          onChange={(e) => setF({ ...f, review_status: e.target.value })} aria-label="Review status">
          <option value="">Any review status</option>
          {["pending", "approved", "modified", "rejected", "not_required"].map((s) => (
            <option key={s} value={s}>{s.replace("_", " ")}</option>
          ))}
        </select>
        <span className="ml-auto self-center text-sm text-slate-400 dark:text-slate-500">
          {wl.data ? `${wl.data.total} patients` : ""}
        </span>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        {wl.isLoading ? <SkeletonRows rows={8} /> :
         wl.error    ? <div className="p-5"><ErrorBox error={wl.error} /></div> :
         items.length === 0 ? <Empty title="No patients match" hint="Try clearing filters." icon={<ClipboardList className="h-8 w-8" />} /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px]">
              <thead><tr className="border-b border-slate-100 dark:border-slate-800">
                {th("Patient", "name")}
                {th("Suggested Interventions")}
                {th("Review")}
                {th("Discharge", "days_to_discharge")}
                {th("")}
              </tr></thead>
              <tbody className="divide-y divide-slate-50 dark:divide-slate-800/60">
                {items.map((p: any) => (
                  <tr key={p.id} className="hover:bg-teal-50/40 dark:hover:bg-teal-950/10 transition-colors">
                    <td className="td">
                      <Link to={`/patients/${p.id}`} className="font-semibold text-slate-800 dark:text-slate-100 hover:text-teal-700 dark:hover:text-teal-400 hover:underline transition-colors">
                        {p.name}
                      </Link>
                      <div className="text-xs text-slate-400 dark:text-slate-500 mt-0.5">{p.mrn} · {p.department}</div>
                    </td>
                    <td className="td">
                      <div className="flex flex-wrap gap-1 max-w-56">
                        {p.interventions.slice(0, 3).map((i: any) => (
                          <span key={i.id} className="badge bg-teal-50 text-teal-700 border border-teal-100 dark:bg-teal-950/40 dark:text-teal-300 dark:border-teal-800" title={i.status}>
                            {i.type}
                          </span>
                        ))}
                        {p.interventions.length === 0 && <span className="text-xs text-slate-400">none planned</span>}
                      </div>
                    </td>
                    <td className="td"><StatusBadge status={p.review_status} /></td>
                    <td className="td whitespace-nowrap">
                      <span className={p.days_to_discharge <= 1 && !p.discharged ? "font-semibold text-rose-600 dark:text-rose-400" : "text-slate-600 dark:text-slate-300"}>
                        {dischargeLabel(p.days_to_discharge, p.discharged)}
                      </span>
                    </td>
                    <td className="td">
                      <div className="flex gap-1.5">
                        <Link className="btn text-xs" to={`/patients/${p.id}`}>Open</Link>
                        <button className="btn text-xs" title="Assign to me" aria-label="Assign to me" onClick={() => assign.mutate(p.id)}>
                          <UserPlus className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
