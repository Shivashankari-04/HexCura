import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, Columns3, Table2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Empty, ErrorBox, Modal, PageHeader, SkeletonRows, StatusBadge, TierBadge } from "../components/ui";
import { api } from "../lib/api";
import { useToast } from "../lib/toast";
import { fmtDate, fmtDateTime } from "../lib/util";

const COLS = ["pending", "contacted", "completed", "missed", "escalated"];

export default function Followups() {
  const toast = useToast();
  const qc = useQueryClient();
  const [view, setView] = useState<"kanban" | "table">("kanban");
  const [overdue, setOverdue] = useState(false);
  const [edit, setEdit] = useState<any>(null);
  const [form, setForm] = useState({ status: "contacted", outcome_notes: "", readmitted_flag: false });
  const [reminder, setReminder] = useState<any>(null);
  const q = useQuery({ queryKey: ["followups", overdue], queryFn: () => api(`/followups${overdue ? "?overdue=true" : ""}`) });

  const save = useMutation({
    mutationFn: () => api(`/followups/${edit.id}`, { method: "PATCH", body: form }),
    onSuccess: () => { toast("Follow-up updated"); setEdit(null); qc.invalidateQueries({ queryKey: ["followups"] }); },
    onError: (e: any) => toast(e.message, "err"),
  });
  const remind = useMutation({
    mutationFn: (id: number) => api(`/followups/${id}/reminders`, { method: "POST" }),
    onSuccess: (r) => setReminder(r), onError: (e: any) => toast(e.message, "err"),
  });
  const send = useMutation({
    mutationFn: (logId: string) => api(`/reminders/${logId}/send`, { method: "POST" }),
    onSuccess: (r) => { toast("Reminder sent (simulated)"); setReminder({ ...reminder, status: r.status }); },
    onError: (e: any) => toast(e.message, "err"),
  });
  const open = (f: any) => { setEdit(f); setForm({ status: f.status === "pending" ? "contacted" : f.status, outcome_notes: f.outcome_notes || "", readmitted_flag: f.readmitted_flag }); };
  const rows: any[] = q.data || [];
  const Card1 = ({ f }: { f: any }) => (
    <div className={`card p-3 text-sm ${f.overdue ? "border-rose-400 dark:border-rose-700" : ""}`}>
      <div className="flex items-start justify-between gap-2"><Link to={`/patients/${f.patient_id}`} className="font-semibold hover:underline">{f.name}</Link><TierBadge tier={f.tier} /></div>
      <p className="text-xs text-slate-500">{f.mrn} - {f.department}</p>
      <p className="mt-1">{f.kind}</p>
      <p className={`text-xs ${f.overdue ? "font-semibold text-rose-600" : "text-slate-500"}`}>{f.overdue ? "OVERDUE - " : "Due "}{fmtDate(f.due_date)}</p>
      {f.readmitted_flag && <span className="badge mt-1 bg-rose-100 text-rose-700">Readmitted</span>}
      <div className="mt-2 flex gap-1"><button className="btn text-xs" onClick={() => open(f)}>Log outcome</button><button className="btn text-xs" onClick={() => remind.mutate(f.id)} title="Generate reminder"><BellRing className="h-3.5 w-3.5" /> Remind</button></div>
    </div>
  );

  return (
    <>
      <PageHeader title="Post-discharge follow-up tracker" sub="Track every call and visit to completion. Overdue items are highlighted." action={
        <div className="flex gap-2">
          <label className="btn cursor-pointer"><input type="checkbox" checked={overdue} onChange={(e) => setOverdue(e.target.checked)} /> Overdue only</label>
          <button className={`btn ${view === "kanban" ? "btn-primary" : ""}`} onClick={() => setView("kanban")}><Columns3 className="h-4 w-4" /> Kanban</button>
          <button className={`btn ${view === "table" ? "btn-primary" : ""}`} onClick={() => setView("table")}><Table2 className="h-4 w-4" /> Table</button>
        </div>
      } />
      {q.error && <ErrorBox error={q.error} />}
      {q.isLoading ? <div className="card"><SkeletonRows rows={8} /></div> : rows.length === 0 ? <div className="card"><Empty title="No follow-ups" hint="They appear when Medium/High-risk patients are scored." /></div> : view === "kanban" ? (
        <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-5">
          {COLS.map((c) => {
            const col = rows.filter((r) => r.status === c);
            return (
              <div key={c} className="rounded-xl bg-slate-100 p-2 dark:bg-slate-900/60">
                <h3 className="mb-2 flex items-center justify-between px-1 text-xs font-semibold uppercase tracking-wide text-slate-500"><span>{c}</span><span>{col.length}</span></h3>
                <div className="max-h-[32rem] space-y-2 overflow-auto">{col.slice(0, 40).map((f) => <Card1 key={f.id} f={f} />)}{col.length > 40 && <p className="p-1 text-center text-xs text-slate-500">+{col.length - 40} more (see table)</p>}</div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="card overflow-x-auto"><table className="w-full min-w-[800px]"><thead className="border-b border-slate-200 dark:border-slate-800"><tr>{["Patient", "Task", "Due", "Status", "Outcome", ""].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{rows.slice(0, 300).map((f) => (
            <tr key={f.id} className={f.overdue ? "bg-rose-50/60 dark:bg-rose-950/30" : ""}>
              <td className="td"><Link className="font-medium hover:underline" to={`/patients/${f.patient_id}`}>{f.name}</Link><div className="text-xs text-slate-500">{f.mrn}</div></td>
              <td className="td">{f.kind}</td><td className={`td ${f.overdue ? "font-semibold text-rose-600" : ""}`}>{fmtDate(f.due_date)}{f.overdue && " (overdue)"}</td>
              <td className="td"><StatusBadge status={f.status} /></td><td className="td max-w-xs truncate" title={f.outcome_notes}>{f.outcome_notes || "-"}</td>
              <td className="td"><div className="flex gap-1"><button className="btn" onClick={() => open(f)}>Log outcome</button><button className="btn" onClick={() => remind.mutate(f.id)}><BellRing className="h-4 w-4" /></button></div></td>
            </tr>))}</tbody></table></div>
      )}

      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit ? `${edit.kind} - ${edit.name}` : ""}>
        <div className="space-y-3 text-sm">
          <label className="block">Status<select className="input mt-1" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>{COLS.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label className="block">Outcome notes {["completed", "missed", "escalated"].includes(form.status) && <span className="text-rose-600">(required)</span>}<textarea className="input mt-1 h-24" value={form.outcome_notes} onChange={(e) => setForm({ ...form, outcome_notes: e.target.value })} /></label>
          <label className="flex items-center gap-2"><input type="checkbox" checked={form.readmitted_flag} onChange={(e) => setForm({ ...form, readmitted_flag: e.target.checked })} /> Patient was readmitted</label>
          <button className="btn btn-primary w-full" disabled={save.isPending} onClick={() => save.mutate()}>Save</button>
        </div>
      </Modal>

      <Modal open={!!reminder} onClose={() => setReminder(null)} title="Reminder preview" wide>
        {reminder && (
          <div className="space-y-3 text-sm">
            <p className="text-xs text-slate-500">Generated by <b>{reminder.source}</b> - status: <b>{reminder.status}</b>. Logged to the document store.</p>
            {reminder.messages.map((m: any, i: number) => (
              <div key={i} className="rounded-xl bg-emerald-50 p-3 dark:bg-emerald-950/40">
                <p className="mb-1 text-xs text-slate-500">{m.channel} - scheduled {fmtDateTime(m.sendAt)}</p><p>{m.text}</p>
              </div>
            ))}
            <button className="btn btn-primary" disabled={send.isPending || reminder.status?.startsWith("sent")} onClick={() => send.mutate(reminder.log_id)}>Simulate send</button>
          </div>
        )}
      </Modal>
    </>
  );
}
