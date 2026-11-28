import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { DischargePanel, InterventionsPanel, Timeline } from "../components/PatientPanels";
import { Card, Empty, ErrorBox, Skeleton, StatusBadge, Tabs } from "../components/ui";
import { api } from "../lib/api";
import { fmtDate } from "../lib/util";

const ICD9: Record<string, string> = {
  "250": "Diabetes Mellitus",         "428": "Heart Failure",
  "414": "Coronary Artery Disease",   "401": "Hypertension",
  "276": "Electrolyte Imbalance",     "427": "Cardiac Arrhythmia",
  "518": "Respiratory / Lung Problem","584": "Acute Kidney Failure",
  "585": "Chronic Kidney Disease",    "491": "Chronic Bronchitis",
  "496": "COPD",                      "486": "Pneumonia",
  "272": "Lipid / Cholesterol Disorder","403": "Hypertensive Renal Disease",
  "599": "Urinary Disorder",          "V58": "Medication Management",
  "410": "Heart Attack",              "425": "Cardiomyopathy",
  "038": "Septicemia",                "571": "Liver Disease",
  "715": "Osteoarthritis",            "710": "Autoimmune Condition",
};

function diagLabel(code: string): string {
  if (!code || code === "?" || code === "Unknown") return "Unknown";
  return ICD9[code.slice(0, 3)] || ICD9[code.slice(0, 2)] || `Diagnosis Code ${code}`;
}

function InfoRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-2.5 border-b border-slate-100 dark:border-slate-800 last:border-0">
      <span className="text-sm text-slate-500 dark:text-slate-400 shrink-0">{label}</span>
      <span className="text-sm font-medium text-slate-800 dark:text-slate-200 text-right">{value ?? "—"}</span>
    </div>
  );
}

const ADMISSION_TYPES: Record<number, string> = {
  1: "Emergency", 2: "Urgent", 3: "Elective", 4: "Newborn", 7: "Trauma Center",
};
const DISCHARGE_DISP: Record<number, string> = {
  1: "Home", 2: "Short-term Hospital", 3: "Skilled Nursing Facility",
  6: "Home Health Care", 7: "Against Medical Advice", 11: "Expired",
};

export default function PatientDetail() {
  const { id } = useParams();
  const [tab, setTab] = useState("history");
  const q   = useQuery({ queryKey: ["patient", id],     queryFn: () => api(`/patients/${id}`) });
  const fus = useQuery({ queryKey: ["patient-fu", id],  queryFn: () => api(`/followups?patient_id=${id}`), enabled: tab === "followups" });

  if (q.isLoading) return <div className="space-y-4"><Skeleton className="h-28" /><Skeleton className="h-96" /></div>;
  if (q.error)     return <ErrorBox error={q.error} />;
  const p = q.data;

  return (
    <>
      <Link to="/worklist" className="no-print mb-3 inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-teal-600 dark:hover:text-teal-400 transition-colors">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Worklist
      </Link>

      {/* Patient header */}
      <div className="card mb-5 p-6 border-l-4 border-teal-500">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-slate-800 dark:text-slate-100">{p.name}</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              {p.mrn} · {p.age?.replace(/[\[\)]/g, "")} yrs · {p.gender} · {p.department}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
              <span className="text-slate-500 dark:text-slate-400">Review: <StatusBadge status={p.review_status} /></span>
              <span className="text-slate-500 dark:text-slate-400">Discharge: <span className="font-medium text-slate-700 dark:text-slate-300">{fmtDate(p.discharge_date)}</span></span>
            </div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={tab} onChange={setTab} tabs={[
        { id: "history",       label: "Patient History"     },
        { id: "interventions", label: "Intervention Plans"  },
        { id: "followups",     label: "Follow-ups"          },
        { id: "discharge",     label: "Discharge Pack"      },
        { id: "timeline",      label: "Timeline"            },
      ]} />

      <div className="mt-5 space-y-4">

        {/* ===== PATIENT HISTORY ===== */}
        {tab === "history" && (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Demographics & Hospital Stay">
              <InfoRow label="Age group"           value={p.age} />
              <InfoRow label="Gender"              value={p.gender} />
              <InfoRow label="Race"                value={p.race} />
              <InfoRow label="Department"          value={p.department} />
              <InfoRow label="Admission type"      value={ADMISSION_TYPES[p.admission_type_id] || `Type ${p.admission_type_id}`} />
              <InfoRow label="Discharge to"        value={DISCHARGE_DISP[p.discharge_disposition_id] || `Code ${p.discharge_disposition_id}`} />
              <InfoRow label="Days in hospital"    value={`${p.time_in_hospital} day${p.time_in_hospital !== 1 ? "s" : ""}`} />
              <InfoRow label="Admit date"          value={fmtDate(p.admit_date)} />
              <InfoRow label="Discharge date"      value={fmtDate(p.discharge_date)} />
            </Card>

            <Card title="Clinical Data">
              <p className="section-label mb-3">Diagnoses</p>
              {[p.diag_1, p.diag_2, p.diag_3].filter(Boolean).map((code: string, i: number) => (
                <div key={i} className="flex items-center gap-2 py-2 border-b border-slate-100 dark:border-slate-800 last:border-0">
                  <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold ${i === 0 ? "bg-teal-100 text-teal-800 dark:bg-teal-900/50 dark:text-teal-300" : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"}`}>
                    {i === 0 ? "Primary" : `Diag ${i + 1}`}
                  </span>
                  <span className="text-sm text-slate-700 dark:text-slate-200">{diagLabel(code)}</span>
                  <span className="ml-auto text-xs text-slate-400 dark:text-slate-500">{code}</span>
                </div>
              ))}
              <p className="section-label mt-4 mb-2">Medications & Labs</p>
              <InfoRow label="HbA1c result"           value={p.a1c_result !== "None" && p.a1c_result !== "?" ? p.a1c_result : "Not tested"} />
              <InfoRow label="Insulin"                value={p.insulin === "No" ? "Not on insulin" : p.insulin} />
              <InfoRow label="Medication change"      value={p.med_change === "Ch" ? "Changed this visit" : "No change"} />
              <InfoRow label="Number of medications"  value={p.num_medications} />
              <InfoRow label="Lab procedures"         value={p.num_lab_procedures} />
              <InfoRow label="Number of diagnoses"    value={p.number_diagnoses} />
            </Card>

            <Card title="Past Encounters">
              <div className="grid grid-cols-3 gap-3">
                {[
                  { label: "Inpatient",  value: p.number_inpatient,  color: "text-teal-700 dark:text-teal-400"  },
                  { label: "Outpatient", value: p.number_outpatient, color: "text-blue-700 dark:text-blue-400"  },
                  { label: "Emergency",  value: p.number_emergency,  color: "text-rose-600 dark:text-rose-400"  },
                ].map(({ label, value, color }) => (
                  <div key={label} className="rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-100 dark:border-slate-700 p-4 text-center">
                    <p className={`text-2xl font-bold ${color}`}>{value}</p>
                    <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">{label}</p>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}

        {/* ===== INTERVENTION PLANS ===== */}
        {tab === "interventions" && (
          <Card title="Intervention Plans">
            <InterventionsPanel patient={p} />
          </Card>
        )}

        {/* ===== FOLLOW-UPS ===== */}
        {tab === "followups" && (
          <Card title="Follow-ups" action={<Link to="/followups" className="text-xs text-teal-600 hover:underline dark:text-teal-400">Open tracker</Link>}>
            {fus.isLoading ? <Skeleton className="h-24" /> : !fus.data?.length ? <Empty title="No follow-ups scheduled" /> : (
              <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                {fus.data.map((f: any) => (
                  <li key={f.id} className="flex items-center justify-between py-3 text-sm">
                    <span className="text-slate-700 dark:text-slate-300">
                      {f.kind} <span className="text-slate-400 dark:text-slate-500">due {fmtDate(f.due_date)}</span>
                    </span>
                    <span className="flex gap-2">
                      {f.overdue && <span className="badge bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300">overdue</span>}
                      <StatusBadge status={f.status} />
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {/* ===== DISCHARGE PACK ===== */}
        {tab === "discharge" && (
          <Card title="Patient-friendly Discharge Pack">
            <DischargePanel patient={p} />
          </Card>
        )}

        {/* ===== TIMELINE ===== */}
        {tab === "timeline" && (
          <Card title="Timeline">
            <Timeline items={p.timeline} />
          </Card>
        )}
      </div>
    </>
  );
}
