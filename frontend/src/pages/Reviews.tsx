import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Card, Empty, ErrorBox, PageHeader, SkeletonRows, StatusBadge, TierBadge } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { dischargeLabel, fmtDateTime, pct } from "../lib/util";

export default function Reviews() {
  const { user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const [sel, setSel] = useState<number | null>(params.get("patient") ? +params.get("patient")! : null);
  const [decision, setDecision] = useState<"approve" | "modify" | "reject">("approve");
  const [comment, setComment] = useState("");
  const [cancel, setCancel] = useState<number[]>([]);
  const queue = useQuery({ queryKey: ["review-queue"], queryFn: () => api("/reviews/queue") });
  const hist = useQuery({ queryKey: ["review-history"], queryFn: () => api("/reviews") });
  const canReview = user?.role === "clinician" || user?.role === "admin";
  const current = queue.data?.find((x: any) => x.patient_id === sel) || queue.data?.[0];

  useEffect(() => { setDecision("approve"); setComment(""); setCancel([]); }, [current?.patient_id]);

  const submit = useMutation({
    mutationFn: () => api("/reviews", { body: { patient_id: current.patient_id, decision, comment, cancel_intervention_ids: cancel } }),
    onSuccess: () => { toast(`Flag ${decision === "approve" ? "approved" : decision === "modify" ? "modified" : "rejected"}`); setSel(null); qc.invalidateQueries(); },
    onError: (e: any) => toast(e.message, "err"),
  });
  const needComment = decision !== "approve" && !comment.trim();

  return (
    <>
      <PageHeader title="Clinician review" sub="Every High-risk flag and intervention plan must be reviewed. Decisions are written to the immutable audit log." />
      {!canReview && <p className="mb-3 rounded-lg bg-sky-50 p-3 text-sm text-sky-800 dark:bg-sky-950 dark:text-sky-200">You are signed in as a care coordinator: the queue is read-only. Sign in as <b>clinician@demo</b> to decide.</p>}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title={`Queue (${queue.data?.length ?? 0})`} className="lg:col-span-1">
          {queue.isLoading ? <SkeletonRows rows={5} /> : !queue.data?.length ? <Empty title="Queue is clear" hint="All High-risk flags have been reviewed." icon={<CheckCircle2 className="h-8 w-8 text-emerald-500" />} /> : (
            <ul className="-m-2 max-h-[34rem] divide-y divide-slate-100 overflow-auto dark:divide-slate-800">
              {queue.data.map((x: any) => (
                <li key={x.patient_id}>
                  <button className={`w-full p-2 text-left ${current?.patient_id === x.patient_id ? "bg-brand-50 dark:bg-brand-900/30" : "hover:bg-slate-50 dark:hover:bg-slate-800"}`} onClick={() => setSel(x.patient_id)}>
                    <div className="flex items-center justify-between"><b className="text-sm">{x.name}</b><span className="text-sm font-semibold">{pct(x.score)}</span></div>
                    <div className="text-xs text-slate-500">{x.mrn} - {x.department} - {dischargeLabel(Math.round((new Date(x.discharge_date + "Z").getTime() - Date.now()) / 86400000), false)}</div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <div className="lg:col-span-2">
          {queue.error && <ErrorBox error={queue.error} />}
          {current && (
            <div className="grid gap-4 md:grid-cols-2">
              <Card title="AI recommendation" action={<span className="text-xs text-slate-500">model {current.model_version}</span>}>
                <div className="mb-2 flex items-center gap-2"><TierBadge tier={current.tier} /><span className="text-2xl font-bold">{pct(current.score)}</span><span className="text-xs text-slate-500">range {pct(current.ci_low)}-{pct(current.ci_high)}</span></div>
                <h4 className="text-xs font-semibold uppercase text-slate-500">Top drivers</h4>
                <ul className="mb-3 space-y-1 text-sm">{current.drivers?.map((d: any) => <li key={d.feature}><span className={d.direction === "up" ? "text-rose-600" : "text-emerald-600"}>{d.direction === "up" ? "▲" : "▼"}</span> {d.text}</li>)}</ul>
                <h4 className="text-xs font-semibold uppercase text-slate-500">Proposed interventions</h4>
                <ul className="space-y-1.5 text-sm">
                  {current.interventions.map((i: any) => (
                    <li key={i.id} className="flex items-start gap-2">
                      {decision === "modify" && <input type="checkbox" className="mt-1" aria-label={`Remove ${i.type}`} checked={cancel.includes(i.id)} onChange={() => setCancel((c) => (c.includes(i.id) ? c.filter((x) => x !== i.id) : [...c, i.id]))} />}
                      <span className={cancel.includes(i.id) ? "line-through opacity-60" : ""}><b>{i.type}</b> <StatusBadge status={i.status} /><br /><span className="text-xs text-slate-500">{i.rationale}</span></span>
                    </li>
                  ))}
                </ul>
                {decision === "modify" && <p className="mt-2 text-xs text-slate-500">Tick interventions to remove from the plan.</p>}
                <Link className="mt-3 inline-block text-xs text-brand-600 hover:underline" to={`/patients/${current.patient_id}`}>Open full patient record</Link>
              </Card>

              <Card title="Clinician decision">
                <fieldset disabled={!canReview} className="space-y-3">
                  <div className="grid grid-cols-3 gap-2" role="radiogroup">
                    {([["approve", "Approve"], ["modify", "Modify"], ["reject", "Reject"]] as const).map(([k, l]) => (
                      <label key={k} className={`cursor-pointer rounded-lg border px-2 py-2 text-center text-sm font-medium ${decision === k ? (k === "reject" ? "border-rose-500 bg-rose-50 dark:bg-rose-950" : "border-brand-500 bg-brand-50 dark:bg-brand-900/30") : "border-slate-200 dark:border-slate-700"}`}>
                        <input type="radio" className="sr-only" name="decision" checked={decision === k} onChange={() => setDecision(k)} />{l}
                      </label>
                    ))}
                  </div>
                  <label className="block text-sm">Comment {decision !== "approve" && <span className="text-rose-600">(required)</span>}
                    <textarea className="input mt-1 h-28" value={comment} onChange={(e) => setComment(e.target.value)} placeholder={decision === "approve" ? "Optional note" : "Explain your decision"} />
                  </label>
                  <button className={`btn w-full ${decision === "reject" ? "btn-danger" : "btn-primary"}`} disabled={needComment || submit.isPending} onClick={() => submit.mutate()}>
                    <ShieldCheck className="h-4 w-4" /> Submit {decision}
                  </button>
                  <p className="text-xs text-slate-500">Approving unlocks interventions for activation. Rejecting cancels the proposed plan.</p>
                </fieldset>
              </Card>
            </div>
          )}
        </div>
      </div>

      <Card title="Recent decisions" className="mt-4">
        {hist.isLoading ? <SkeletonRows rows={3} /> : !hist.data?.length ? <Empty title="No decisions yet" /> : (
          <div className="overflow-x-auto"><table className="w-full min-w-[640px]"><thead><tr><th className="th">When</th><th className="th">Patient</th><th className="th">Reviewer</th><th className="th">AI said</th><th className="th">Clinician decided</th><th className="th">Comment</th></tr></thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">{hist.data.slice(0, 15).map((r: any) => (
              <tr key={r.id}><td className="td">{fmtDateTime(r.created_at)}</td><td className="td"><Link className="hover:underline" to={`/patients/${r.patient_id}`}>{r.mrn}</Link></td><td className="td">{r.reviewer}</td>
                <td className="td">{r.ai?.tier} {pct(r.ai?.score)}</td><td className="td"><StatusBadge status={r.decision === "approve" ? "approved" : r.decision === "modify" ? "modified" : "rejected"} /></td><td className="td max-w-xs truncate" title={r.comment}>{r.comment || "-"}</td></tr>
            ))}</tbody></table></div>
        )}
      </Card>
    </>
  );
}
