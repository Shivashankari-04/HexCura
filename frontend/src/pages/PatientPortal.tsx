import { useQuery } from "@tanstack/react-query";
import {
  Activity, Calendar, CheckCircle, Clock, FileText,
  FlaskConical, HeartPulse, Pill, User, XCircle,
} from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";

/* ---- helpers ---- */
function fmtDate(iso: string | null | undefined) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
}

const ICD9_LABELS: Record<string, string> = {
  "250": "Diabetes Mellitus",
  "428": "Congestive Heart Failure",
  "414": "Coronary Artery Disease",
  "401": "High Blood Pressure (Hypertension)",
  "276": "Electrolyte Imbalance",
  "427": "Heart Rhythm Disorder (Arrhythmia)",
  "518": "Respiratory / Lung Problem",
  "584": "Acute Kidney Failure",
  "585": "Chronic Kidney Disease",
  "491": "Chronic Bronchitis",
  "496": "COPD (Breathing Difficulty)",
  "486": "Pneumonia (Lung Infection)",
  "272": "High Cholesterol",
  "403": "Hypertensive Renal Disease",
  "710": "Autoimmune Condition",
  "715": "Osteoarthritis (Joint Pain)",
  "V58": "Follow-up / Medication Management",
  "599": "Urinary Tract Disorder",
  "410": "Heart Attack (Myocardial Infarction)",
  "412": "Previous Heart Attack",
  "425": "Heart Muscle Disease (Cardiomyopathy)",
  "038": "Septicemia (Blood Infection)",
  "571": "Liver Disease",
};

function icd9Label(code: string): string {
  if (!code || code === "?" || code === "Unknown") return "";
  for (const prefix of [code.slice(0, 3), code.slice(0, 2)]) {
    if (ICD9_LABELS[prefix]) return ICD9_LABELS[prefix];
  }
  return `Diagnosis Code ${code}`;
}

/** Build a plain-language discharge summary from patient data */
function buildDischargeSummary(me: any, hist: any, meds: any): Section[] {
  const primaryDiag  = hist?.diagnoses?.find((d: any) => d.primary && d.label !== "Unknown");
  const otherDiags   = hist?.diagnoses?.filter((d: any) => !d.primary && d.label && d.label !== "Unknown") || [];
  const condition    = primaryDiag?.label || "your health condition";
  const stayDays     = me?.time_in_hospital ?? 0;
  const a1c          = hist?.a1c_result;
  const hasInsulin   = meds?.insulin_raw && meds.insulin_raw !== "No";
  const medChanged   = meds?.med_change?.includes("adjusted");
  const numMeds      = meds?.num_medications ?? 0;

  const sections: Section[] = [];

  // 1 — Why you were here
  sections.push({
    icon: "🏥",
    heading: "Why You Were in Hospital",
    color: "blue",
    lines: [
      `You were admitted because of **${condition}**.`,
      ...(otherDiags.length ? [`Other health problems treated during your stay: ${otherDiags.map((d: any) => d.label).join(", ")}.`] : []),
      `You were in hospital for **${stayDays} day${stayDays !== 1 ? "s" : ""}**.`,
    ],
  });

  // 2 — Medications
  const medLines = [
    `You are currently on **${numMeds} medication${numMeds !== 1 ? "s" : ""}**.`,
  ];
  if (hasInsulin) medLines.push(`Your insulin has been **${meds.insulin?.toLowerCase()}** — please follow the dosage your doctor prescribed.`);
  if (medChanged) medLines.push("Your medications were **adjusted** during this visit. Make sure you take the updated medicines only.");
  medLines.push("Never stop or change your medicines without asking your doctor first.");
  sections.push({ icon: "💊", heading: "Your Medications", color: "purple", lines: medLines });

  // 3 — Test results
  const labLines: string[] = [];
  if (a1c && a1c !== "Not tested") labLines.push(`Your HbA1c (blood sugar control) test result: **${a1c}**.`);
  labLines.push(`${hist?.num_lab_procedures ?? 0} laboratory tests were done during your stay.`);
  if (hist?.number_diagnoses > 1) labLines.push(`You were treated for **${hist.number_diagnoses} health conditions** during this admission.`);
  sections.push({ icon: "🔬", heading: "Your Test Results", color: "teal", lines: labLines });

  // 4 — Warning signs
  sections.push({
    icon: "⚠️",
    heading: "Warning Signs — When to Call a Doctor",
    color: "rose",
    lines: buildWarnings(primaryDiag?.code || ""),
  });

  // 5 — What to do next
  sections.push({
    icon: "📋",
    heading: "What You Should Do Next",
    color: "green",
    lines: [
      "Attend **all your follow-up appointments** listed on this portal.",
      "Take your medicines exactly as prescribed — same time every day.",
      "Eat a balanced diet and limit salt, sugar, and oily food.",
      "If you feel unwell, do not wait — go to the nearest hospital or call your doctor.",
      "Bring this summary and your medicines list to every doctor's visit.",
    ],
  });

  return sections;
}

function buildWarnings(icdCode: string): string[] {
  const code = icdCode.slice(0, 3);
  if (["428", "425", "414", "410", "412", "427"].includes(code)) {
    return [
      "Chest pain, pressure, or tightness — go to the emergency room immediately.",
      "Sudden shortness of breath or difficulty breathing.",
      "Swelling in your legs, feet, or ankles.",
      "Irregular or very fast heartbeat.",
      "Sudden dizziness or fainting.",
    ];
  }
  if (["250"].includes(code)) {
    return [
      "Blood sugar very high (over 250) or very low (under 70) — seek help right away.",
      "Unusual thirst, frequent urination, or blurry vision.",
      "Cuts or wounds on your feet that are not healing.",
      "Nausea, vomiting, or stomach pain.",
      "Feeling confused or very tired.",
    ];
  }
  if (["491", "496", "518", "486"].includes(code)) {
    return [
      "Difficulty breathing even at rest.",
      "Coughing up blood or dark-coloured mucus.",
      "Lips or fingernails turning blue.",
      "High fever with chills.",
      "Chest pain when breathing.",
    ];
  }
  if (["584", "585", "403"].includes(code)) {
    return [
      "Swelling in legs or ankles.",
      "Very little or no urine output.",
      "Severe fatigue or confusion.",
      "Nausea, vomiting, or loss of appetite.",
      "High blood pressure readings above your normal range.",
    ];
  }
  if (["401"].includes(code)) {
    return [
      "Severe headache or blurred vision — could mean very high blood pressure.",
      "Chest pain or shortness of breath.",
      "Sudden numbness or weakness on one side of the body.",
      "Difficulty speaking or understanding speech.",
      "Sudden severe dizziness.",
    ];
  }
  // Generic
  return [
    "Fever above 38.5°C (101.3°F).",
    "Sudden worsening of your symptoms.",
    "Severe pain that is not controlled by your medicines.",
    "Any new or unusual symptoms you are worried about.",
    "If you cannot eat, drink, or take your medicines for more than 24 hours.",
  ];
}

type Section = { icon: string; heading: string; color: string; lines: string[] };

const colorClass: Record<string, string> = {
  blue:   "bg-blue-50 border-blue-200 dark:bg-blue-950/30 dark:border-blue-800",
  purple: "bg-purple-50 border-purple-200 dark:bg-purple-950/30 dark:border-purple-800",
  teal:   "bg-teal-50 border-teal-200 dark:bg-teal-950/30 dark:border-teal-800",
  rose:   "bg-rose-50 border-rose-200 dark:bg-rose-950/30 dark:border-rose-800",
  green:  "bg-emerald-50 border-emerald-200 dark:bg-emerald-950/30 dark:border-emerald-800",
};
const headingColor: Record<string, string> = {
  blue:   "text-blue-800 dark:text-blue-300",
  purple: "text-purple-800 dark:text-purple-300",
  teal:   "text-teal-800 dark:text-teal-300",
  rose:   "text-rose-800 dark:text-rose-300",
  green:  "text-emerald-800 dark:text-emerald-300",
};

function renderLine(line: string) {
  // Bold **text**
  const parts = line.split(/\*\*(.*?)\*\*/g);
  return parts.map((p, i) => i % 2 === 1 ? <strong key={i}>{p}</strong> : p);
}

/* ---- Sub-components ---- */
function StatusPill({ status }: { status: string }) {
  const map: Record<string, string> = {
    pending:   "bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300",
    completed: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300",
    missed:    "bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300",
    overdue:   "bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300",
    contacted: "bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300",
    escalated: "bg-orange-100 text-orange-800 dark:bg-orange-950/50 dark:text-orange-300",
  };
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${map[status] || "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>{status}</span>;
}

function InfoRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-2.5 border-b border-slate-100 dark:border-slate-800 last:border-0">
      <span className="text-sm text-slate-500 dark:text-slate-400 shrink-0">{label}</span>
      <span className="text-sm font-medium text-slate-800 dark:text-slate-200 text-right">{value || "—"}</span>
    </div>
  );
}

function SectionCard({ title, icon, children }: { title: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm overflow-hidden">
      <div className="flex items-center gap-2.5 border-b border-slate-100 dark:border-slate-800 px-5 py-3.5">
        <span className="text-teal-600 dark:text-teal-400">{icon}</span>
        <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 uppercase tracking-wide">{title}</h3>
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}

function LoadingCard() {
  return <div className="rounded-2xl bg-slate-100 dark:bg-slate-800 h-40 animate-pulse" />;
}
function ErrorCard() {
  return <div className="rounded-2xl border border-rose-200 bg-rose-50 dark:bg-rose-950/30 p-6 text-center text-rose-600 dark:text-rose-400 text-sm">Failed to load data. Please refresh the page.</div>;
}

/* ---- Main component ---- */
export default function PatientPortal() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const [tab, setTab] = useState<"history" | "medications" | "followups" | "discharge">("history");

  const meQ   = useQuery({ queryKey: ["portal-me"],   queryFn: () => api("/patient/me") });
  const histQ = useQuery({ queryKey: ["portal-history"], queryFn: () => api("/patient/history"),    enabled: tab === "history"    || tab === "discharge" });
  const medQ  = useQuery({ queryKey: ["portal-meds"],    queryFn: () => api("/patient/medications"), enabled: tab === "medications" || tab === "discharge" });
  const fuQ   = useQuery({ queryKey: ["portal-fu"],      queryFn: () => api("/patient/followups"),   enabled: tab === "followups"  });

  const p = meQ.data;
  const handleLogout = () => { logout(); nav("/login"); };
  const nextPending  = fuQ.data?.find((f: any) => f.status === "pending" || f.status === "overdue");

  const tabs = [
    { id: "history",    label: "My Health",      icon: Activity    },
    { id: "medications", label: "Medications",    icon: Pill        },
    { id: "followups",  label: "Appointments",    icon: Calendar    },
    { id: "discharge",  label: "My Summary",      icon: FileText    },
  ] as const;

  const dischargeSections = (histQ.data && medQ.data && p)
    ? buildDischargeSummary(p, histQ.data, medQ.data)
    : null;

  return (
    <div className="min-h-screen bg-stone-50 dark:bg-slate-950">
      {/* Header */}
      <header className="bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 shadow-sm sticky top-0 z-10">
        <div className="max-w-3xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2 font-bold text-teal-700 dark:text-teal-400">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">
              <HeartPulse className="h-4 w-4" />
            </div>
            <span className="text-base">HexCura</span>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-300">
              <User className="h-3.5 w-3.5" /><span>{user?.name}</span>
            </div>
            <button onClick={handleLogout} className="text-sm text-slate-400 hover:text-rose-500 dark:hover:text-rose-400 transition-colors">Sign out</button>
          </div>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-4 py-6 space-y-5">

        {/* Patient summary card */}
        {meQ.isLoading ? (
          <div className="rounded-2xl bg-slate-100 dark:bg-slate-800 h-28 animate-pulse" />
        ) : p ? (
          <div className="rounded-2xl bg-gradient-to-r from-teal-600 to-teal-800 p-6 text-white shadow-md">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h1 className="text-xl font-bold">{p.name}</h1>
                <p className="text-teal-100 text-sm mt-1">MRN: {p.mrn} · {p.age} yrs · {p.gender} · {p.department}</p>
                {histQ.data && (
                  <p className="text-teal-100 text-sm mt-1">
                    Primary condition: <strong className="text-white">{histQ.data.diagnoses?.[0]?.label || "See health history"}</strong>
                  </p>
                )}
              </div>
              <div className="text-right text-sm text-teal-100 space-y-0.5">
                <div>Admitted: <strong className="text-white">{fmtDate(p.admit_date)}</strong></div>
                <div>Discharged: <strong className="text-white">{fmtDate(p.discharge_date)}</strong></div>
                <div>Stay: <strong className="text-white">{p.time_in_hospital} day{p.time_in_hospital !== 1 ? "s" : ""}</strong></div>
              </div>
            </div>
          </div>
        ) : null}

        {/* Upcoming appointment banner */}
        {tab === "followups" && nextPending && (
          <div className={`flex items-start gap-3 p-4 rounded-2xl border ${nextPending.status === "overdue" ? "bg-rose-50 border-rose-200 dark:bg-rose-950/30 dark:border-rose-800" : "bg-teal-50 border-teal-200 dark:bg-teal-950/30 dark:border-teal-800"}`}>
            <Clock className={`h-5 w-5 mt-0.5 flex-shrink-0 ${nextPending.status === "overdue" ? "text-rose-500" : "text-teal-600"}`} />
            <div>
              <p className={`font-semibold text-sm ${nextPending.status === "overdue" ? "text-rose-800 dark:text-rose-300" : "text-teal-800 dark:text-teal-300"}`}>
                {nextPending.status === "overdue" ? "⚠ You have an overdue appointment" : "Your next appointment"}
              </p>
              <p className={`text-sm mt-0.5 ${nextPending.status === "overdue" ? "text-rose-700 dark:text-rose-400" : "text-teal-700 dark:text-teal-400"}`}>
                <strong>{nextPending.kind}</strong> — scheduled for <strong>{fmtDate(nextPending.due_date)}</strong>
              </p>
            </div>
          </div>
        )}

        {/* Tabs */}
        <div className="flex gap-1 rounded-2xl bg-slate-100 dark:bg-slate-800/80 p-1.5">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => setTab(id as any)}
              className={`flex flex-1 items-center justify-center gap-1.5 rounded-xl py-2 text-xs sm:text-sm font-medium transition-all ${tab === id ? "bg-white dark:bg-slate-900 text-teal-700 dark:text-teal-400 shadow-sm" : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"}`}>
              <Icon className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              <span className="hidden sm:inline">{label}</span>
              <span className="sm:hidden">{label.split(" ")[0]}</span>
            </button>
          ))}
        </div>

        {/* ===== HEALTH HISTORY ===== */}
        {tab === "history" && (
          histQ.isLoading ? <LoadingCard /> : histQ.error ? <ErrorCard /> : histQ.data ? (
            <>
              <SectionCard title="Your Diagnoses" icon={<Activity className="h-4 w-4" />}>
                <div className="space-y-2.5">
                  {histQ.data.diagnoses.filter((d: any) => d.label && d.label !== "Unknown").map((d: any, i: number) => (
                    <div key={i} className="flex items-center gap-3 py-1">
                      <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold ${d.primary ? "bg-teal-100 text-teal-800 dark:bg-teal-900/50 dark:text-teal-300" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>
                        {d.primary ? "Primary" : `Diag ${i + 1}`}
                      </span>
                      <span className="text-sm font-medium text-slate-800 dark:text-slate-200">{d.label}</span>
                      <span className="ml-auto text-xs text-slate-400 dark:text-slate-500">ICD-9: {d.code}</span>
                    </div>
                  ))}
                  {histQ.data.diagnoses.every((d: any) => !d.label || d.label === "Unknown") && (
                    <p className="text-sm text-slate-400">No diagnosis details available.</p>
                  )}
                </div>
              </SectionCard>

              <SectionCard title="Lab & Clinical Summary" icon={<FlaskConical className="h-4 w-4" />}>
                <InfoRow label="HbA1c (Blood Sugar Control)" value={histQ.data.a1c_result} />
                <InfoRow label="Laboratory Tests Done" value={histQ.data.num_lab_procedures} />
                <InfoRow label="Procedures Performed" value={histQ.data.num_procedures} />
                <InfoRow label="Total Health Conditions" value={histQ.data.number_diagnoses} />
                <InfoRow label="Days in Hospital" value={`${histQ.data.time_in_hospital} day${histQ.data.time_in_hospital !== 1 ? "s" : ""}`} />
              </SectionCard>

              <SectionCard title="Past Visit History" icon={<Clock className="h-4 w-4" />}>
                <div className="grid grid-cols-3 gap-3">
                  {[
                    { label: "Inpatient Visits",   value: histQ.data.past_visits.inpatient,  color: "text-teal-700 dark:text-teal-400"  },
                    { label: "Outpatient Visits",   value: histQ.data.past_visits.outpatient, color: "text-blue-700 dark:text-blue-400"  },
                    { label: "Emergency Visits",    value: histQ.data.past_visits.emergency,  color: "text-rose-600 dark:text-rose-400"  },
                  ].map(({ label, value, color }) => (
                    <div key={label} className="rounded-xl bg-slate-50 dark:bg-slate-800/60 p-4 text-center border border-slate-100 dark:border-slate-700">
                      <p className={`text-2xl font-bold ${color}`}>{value}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 leading-tight">{label}</p>
                    </div>
                  ))}
                </div>
              </SectionCard>
            </>
          ) : null
        )}

        {/* ===== MEDICATIONS ===== */}
        {tab === "medications" && (
          medQ.isLoading ? <LoadingCard /> : medQ.error ? <ErrorCard /> : medQ.data ? (
            <>
              <SectionCard title="Medication Overview" icon={<Pill className="h-4 w-4" />}>
                <div className="grid grid-cols-2 gap-4 mb-4">
                  <div className="rounded-xl bg-purple-50 dark:bg-purple-950/30 border border-purple-100 dark:border-purple-800 p-4 text-center">
                    <p className="text-3xl font-bold text-purple-700 dark:text-purple-400">{medQ.data.num_medications}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">Total medicines</p>
                  </div>
                  <div className="rounded-xl bg-teal-50 dark:bg-teal-950/30 border border-teal-100 dark:border-teal-800 p-4 text-center">
                    <p className={`text-lg font-bold mt-1 ${medQ.data.diabetes_med === "Yes" ? "text-teal-700 dark:text-teal-400" : "text-slate-500 dark:text-slate-400"}`}>
                      {medQ.data.diabetes_med === "Yes" ? "✓ Yes" : "✗ No"}
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">On prescribed medication</p>
                  </div>
                </div>
                <InfoRow label="Insulin Status" value={
                  <span className={medQ.data.insulin_raw === "No" ? "text-slate-400 dark:text-slate-500" : "font-semibold text-teal-700 dark:text-teal-400"}>
                    {medQ.data.insulin}
                  </span>
                } />
                <InfoRow label="Medication Changes This Visit" value={medQ.data.med_change} />
                <InfoRow label="HbA1c Test Result" value={
                  <span className={medQ.data.a1c_result === "Not tested" ? "text-slate-400 dark:text-slate-500" : "font-medium text-slate-800 dark:text-slate-200"}>
                    {medQ.data.a1c_result}
                  </span>
                } />
              </SectionCard>

              <div className="rounded-2xl border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-950/20 p-4 text-sm text-blue-800 dark:text-blue-300 leading-relaxed">
                <strong>Important:</strong> This shows your medication record from your hospital visit. For your complete current list, always check with your doctor or pharmacist before making any changes.
              </div>
            </>
          ) : null
        )}

        {/* ===== APPOINTMENTS ===== */}
        {tab === "followups" && (
          fuQ.isLoading ? <LoadingCard /> : fuQ.error ? <ErrorCard /> :
          !fuQ.data?.length ? (
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-10 text-center">
              <Calendar className="h-10 w-10 mx-auto mb-3 text-slate-200 dark:text-slate-700" />
              <p className="font-medium text-slate-600 dark:text-slate-300">No follow-up appointments yet</p>
              <p className="text-sm text-slate-400 dark:text-slate-500 mt-1">Your care team will schedule appointments as needed.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {fuQ.data.map((f: any) => {
                const isOverdueMissed = f.status === "overdue" || f.status === "missed";
                const isDone = f.status === "completed";
                return (
                  <div key={f.id} className={`rounded-2xl border p-4 bg-white dark:bg-slate-900 shadow-sm ${isOverdueMissed ? "border-rose-200 dark:border-rose-800" : isDone ? "border-emerald-200 dark:border-emerald-800" : "border-slate-200 dark:border-slate-700"}`}>
                    <div className="flex items-start justify-between gap-3 flex-wrap">
                      <div className="flex items-start gap-3">
                        <div className={`mt-0.5 h-9 w-9 rounded-xl flex items-center justify-center shrink-0 ${isOverdueMissed ? "bg-rose-100 dark:bg-rose-950/50" : isDone ? "bg-emerald-100 dark:bg-emerald-950/50" : "bg-amber-100 dark:bg-amber-950/50"}`}>
                          {isDone ? <CheckCircle className="h-4.5 w-4.5 text-emerald-600 dark:text-emerald-400" /> : isOverdueMissed ? <XCircle className="h-4.5 w-4.5 text-rose-500" /> : <Clock className="h-4.5 w-4.5 text-amber-600 dark:text-amber-400" />}
                        </div>
                        <div>
                          <p className="font-semibold text-sm text-slate-800 dark:text-slate-100">{f.kind}</p>
                          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Due: {fmtDate(f.due_date)}</p>
                          {f.outcome_notes && <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 italic">"{f.outcome_notes}"</p>}
                        </div>
                      </div>
                      <StatusPill status={f.status} />
                    </div>
                  </div>
                );
              })}
            </div>
          )
        )}

        {/* ===== MY SUMMARY (Discharge) ===== */}
        {tab === "discharge" && (
          (histQ.isLoading || medQ.isLoading || meQ.isLoading) ? <LoadingCard /> :
          !dischargeSections ? <ErrorCard /> : (
            <>
              <div className="rounded-2xl bg-gradient-to-r from-teal-600 to-teal-800 p-5 text-white">
                <h2 className="font-bold text-lg">Your Health Summary</h2>
                <p className="text-teal-100 text-sm mt-1">
                  This is a plain-language summary of your hospital visit — what happened, your medicines, and what to do next.
                </p>
              </div>

              {dischargeSections.map((section, i) => (
                <div key={i} className={`rounded-2xl border p-5 ${colorClass[section.color]}`}>
                  <div className="flex items-center gap-2.5 mb-3">
                    <span className="text-xl">{section.icon}</span>
                    <h3 className={`font-bold text-sm uppercase tracking-wide ${headingColor[section.color]}`}>{section.heading}</h3>
                  </div>
                  <ul className="space-y-2">
                    {section.lines.map((line, j) => (
                      <li key={j} className={`flex items-start gap-2 text-sm leading-relaxed ${headingColor[section.color]}`}>
                        <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-current shrink-0 opacity-60" />
                        <span>{renderLine(line)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}

              <div className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-4 text-xs text-slate-500 dark:text-slate-400 text-center">
                This summary is generated from your hospital record and is for informational purposes only. It does not replace advice from your doctor.
              </div>
            </>
          )
        )}
      </main>
    </div>
  );
}
