export const pct = (x?: number | null, digits = 0) => (x == null ? "-" : `${(x * 100).toFixed(digits)}%`);
export const money = (x?: number | null) => (x == null ? "-" : `$${Math.round(x).toLocaleString()}`);
export const fmtDate = (s?: string | null) => (s ? new Date(s + (s.endsWith("Z") ? "" : "Z")).toLocaleDateString(undefined, { day: "2-digit", month: "short" }) : "-");
export const fmtDateTime = (s?: string | null) => (s ? new Date(s + (s.endsWith("Z") ? "" : "Z")).toLocaleString(undefined, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "-");

export const FEATURE_LABEL: Record<string, string> = {
  age_mid: "Age", time_in_hospital: "Length of stay", num_lab_procedures: "Lab tests", num_procedures: "Procedures",
  num_medications: "Medications", number_outpatient: "Outpatient visits", number_emergency: "ER visits",
  number_inpatient: "Prior admissions", number_diagnoses: "Diagnoses", prior_visits_total: "Total prior visits",
  comorbidity_count: "Chronic conditions", insulin_change: "Insulin change", insulin_use: "On insulin",
  med_changed: "Medication change", diabetes_med: "Diabetes meds", a1c_tested: "A1C tested", a1c_high: "High A1C",
};
export const featureLabel = (f: string) =>
  FEATURE_LABEL[f] ||
  (f.startsWith("diag_") ? `Dx: ${f.slice(5)}` : f.startsWith("discharge_") ? `Discharge: ${f.slice(10)}` : f.startsWith("adm_") ? `Admission: ${f.slice(4)}` : f);

export const TIER_COLOR: Record<string, string> = { High: "#e11d48", Medium: "#f59e0b", Low: "#10b981" };

export function dischargeLabel(days: number, discharged: boolean) {
  if (discharged) return days === 0 ? "Discharged today" : `Discharged ${-days}d ago`;
  return days <= 0 ? "Discharge today" : days === 1 ? "Tomorrow" : `In ${days}d`;
}

export const RESOURCE_LABEL: Record<string, string> = {
  call: "Calls", med_review: "Medication reviews", pcp_appt: "PCP appointments", education: "Education sessions",
  social_work: "Social work", home_visit: "Home visits", transport: "Transport",
};
