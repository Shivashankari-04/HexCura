import { HeartPulse, User as UserIcon } from "lucide-react";
import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";

const STAFF_DEMO = [
  { email: "clinician@demo",   label: "Clinician",        note: "Reviews patient history & interventions", color: "indigo" },
  { email: "coordinator@demo", label: "Care Coordinator", note: "Manages worklist & follow-ups",           color: "teal"   },
  { email: "admin@demo",       label: "Admin",            note: "Full access + demo reset",               color: "amber"  },
];

const colorMap: Record<string, string> = {
  indigo: "border-indigo-200 bg-indigo-50 dark:border-indigo-800 dark:bg-indigo-950/30",
  teal:   "border-teal-200 bg-teal-50 dark:border-teal-800 dark:bg-teal-950/30",
  amber:  "border-amber-200 bg-amber-50 dark:border-amber-800 dark:bg-amber-950/30",
};
const colorActive: Record<string, string> = {
  indigo: "ring-2 ring-indigo-400 border-indigo-400",
  teal:   "ring-2 ring-teal-400 border-teal-400",
  amber:  "ring-2 ring-amber-400 border-amber-400",
};

export default function Login() {
  const { user, login } = useAuth();
  const nav = useNavigate();
  const [tab, setTab] = useState<"staff" | "patient">("staff");
  const [email, setEmail] = useState("coordinator@demo");
  const [password, setPassword] = useState("demo1234");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={user.role === "patient" ? "/patient-portal" : "/"} replace />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      const role = await login(email, password);
      nav(role === "patient" ? "/patient-portal" : "/");
    } catch (ex: any) { setErr(ex.message); }
    finally { setBusy(false); }
  };

  const switchToPatient = () => {
    setTab("patient"); setEmail(""); setPassword(""); setErr("");
  };
  const switchToStaff = () => {
    setTab("staff"); setEmail("coordinator@demo"); setPassword("demo1234"); setErr("");
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-stone-50 to-teal-50 dark:from-slate-950 dark:to-slate-900 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid lg:grid-cols-5 gap-0 overflow-hidden rounded-3xl shadow-2xl">

        {/* Left panel */}
        <div className="hidden lg:flex lg:col-span-2 flex-col justify-between bg-gradient-to-b from-teal-700 to-teal-900 p-8 text-white">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/20">
              <HeartPulse className="h-5 w-5" />
            </div>
            <span className="text-lg font-bold">HexCura</span>
          </div>
          <div>
            <h1 className="text-3xl font-bold leading-snug">Smarter Predictions,<br />Safer Recoveries.</h1>
            <p className="mt-3 text-sm text-teal-100 leading-relaxed">
              A unified platform for clinicians, coordinators, and patients — bringing history, interventions, and follow-ups together.
            </p>
          </div>
          <p className="text-xs text-teal-200">AI-assisted decision support. Not a diagnostic tool.</p>
        </div>

        {/* Right panel */}
        <div className="lg:col-span-3 bg-white dark:bg-slate-900 p-8">
          {/* Mobile logo */}
          <div className="flex lg:hidden items-center gap-2 mb-6">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">
              <HeartPulse className="h-4 w-4" />
            </div>
            <div>
              <span className="font-bold text-slate-800 dark:text-slate-100">HexCura</span>
              <p className="text-xs text-slate-400">Smarter Predictions, Safer Recoveries.</p>
            </div>
          </div>

          {/* Tab switcher */}
          <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 mb-6">
            <button type="button" onClick={switchToStaff}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition-all ${tab === "staff" ? "bg-white dark:bg-slate-700 text-slate-800 dark:text-slate-100 shadow-sm" : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"}`}>
              Staff Login
            </button>
            <button type="button" onClick={switchToPatient}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-sm font-medium transition-all ${tab === "patient" ? "bg-white dark:bg-slate-700 text-teal-700 dark:text-teal-300 shadow-sm" : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"}`}>
              <UserIcon className="h-3.5 w-3.5" /> Patient Login
            </button>
          </div>

          <form onSubmit={submit} className="space-y-5">
            <div>
              <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100">
                {tab === "patient" ? "Welcome to HexCura" : "Sign in to HexCura"}
              </h2>
              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                {tab === "patient"
                  ? "Enter your credentials to view your health history and appointments."
                  : "Select your role or enter your credentials below."}
              </p>
            </div>

            {/* Staff quick-select */}
            {tab === "staff" && (
              <div className="space-y-2">
                {STAFF_DEMO.map((d) => (
                  <button type="button" key={d.email}
                    onClick={() => { setEmail(d.email); setPassword("demo1234"); }}
                    className={`flex w-full items-center gap-3 rounded-xl border p-3 text-left transition-all ${email === d.email ? colorActive[d.color] : "border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600"} ${colorMap[d.color]}`}>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">{d.label}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{d.note}</p>
                    </div>
                    <code className="text-xs text-slate-400 dark:text-slate-500 shrink-0">{d.email}</code>
                  </button>
                ))}
              </div>
            )}

            {/* Patient login — just credentials, no sample IDs shown */}
            {tab === "patient" && (
              <div className="rounded-xl bg-teal-50 dark:bg-teal-950/30 border border-teal-100 dark:border-teal-900 p-4">
                <div className="flex items-start gap-2.5">
                  <UserIcon className="h-4 w-4 text-teal-600 dark:text-teal-400 mt-0.5 shrink-0" />
                  <p className="text-sm text-teal-800 dark:text-teal-300">
                    Enter your registered email and password to access your personal health portal.
                    Contact your care team if you need login assistance.
                  </p>
                </div>
              </div>
            )}

            {/* Credentials */}
            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Email</label>
                <input className="input" value={email} onChange={(e) => setEmail(e.target.value)}
                  autoComplete="username" placeholder={tab === "patient" ? "Your registered email" : ""} />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Password</label>
                <input className="input" type="password" value={password}
                  onChange={(e) => setPassword(e.target.value)} autoComplete="current-password"
                  placeholder={tab === "patient" ? "Your password" : ""} />
              </div>
            </div>

            {err && (
              <p className="rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 px-3 py-2 text-sm text-rose-600 dark:text-rose-400">
                {err}
              </p>
            )}

            <button
              className="w-full rounded-xl py-2.5 text-sm font-semibold text-white bg-teal-600 hover:bg-teal-700 transition-colors disabled:opacity-50"
              disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
            </button>

            {tab === "staff" && (
              <p className="text-center text-xs text-slate-400 dark:text-slate-500">
                Demo password for all staff: <code className="font-mono">demo1234</code>
              </p>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}
