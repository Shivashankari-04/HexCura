import clsx from "clsx";
import { X } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { TIER_COLOR, pct } from "../lib/util";

/* ---- Card ---- */
export function Card({ title, action, children, className }: {
  title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={clsx("card", className)}>
      {(title || action) && (
        <header className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-3.5 dark:border-slate-800">
          <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-200">{title}</h2>
          {action}
        </header>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

/* ---- Skeletons ---- */
export const Skeleton = ({ className = "h-6 w-full" }: { className?: string }) =>
  <div className={clsx("skeleton", className)} />;

export function SkeletonRows({ rows = 6 }: { rows?: number }) {
  return (
    <div className="space-y-2 p-5">
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
    </div>
  );
}

/* ---- Empty state ---- */
export function Empty({ title, hint, icon }: { title: string; hint?: string; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
      {icon && <div className="text-slate-300 dark:text-slate-600">{icon}</div>}
      <p className="font-medium text-slate-600 dark:text-slate-300">{title}</p>
      {hint && <p className="max-w-sm text-sm text-slate-400 dark:text-slate-500">{hint}</p>}
    </div>
  );
}

/* ---- Error box ---- */
export function ErrorBox({ error }: { error: any }) {
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
      {error?.message || "Something went wrong"}
    </div>
  );
}

/* ---- Tier badge ---- */
const tierCls: Record<string, string> = {
  High:   "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  Medium: "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
  Low:    "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300",
};
export const TierBadge = ({ tier }: { tier?: string | null }) =>
  <span className={clsx("badge", tierCls[tier || ""] || "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300")}>{tier || "n/a"}</span>;

/* ---- Status badge ---- */
const statusCls: Record<string, string> = {
  pending:      "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  approved:     "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  modified:     "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300",
  rejected:     "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  not_required: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
  suggested:    "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  planned:      "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300",
  active:       "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  completed:    "bg-teal-100 text-teal-800 dark:bg-teal-950 dark:text-teal-300",
  cancelled:    "bg-slate-200 text-slate-500 line-through dark:bg-slate-800 dark:text-slate-400",
  contacted:    "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300",
  missed:       "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300",
  escalated:    "bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300",
};
export const StatusBadge = ({ status }: { status: string }) =>
  <span className={clsx("badge", statusCls[status] || statusCls.suggested)}>{status.replace(/_/g, " ")}</span>;

/* ---- Stat card ---- */
export function Stat({ label, value, hint, tone }: {
  label: string; value: ReactNode; hint?: string; tone?: "bad" | "warn" | "good";
}) {
  const c = tone === "bad" ? "text-rose-600" : tone === "warn" ? "text-amber-600" : tone === "good" ? "text-emerald-600" : "text-slate-800 dark:text-slate-100";
  return (
    <div className="card p-5">
      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">{label}</p>
      <p className={clsx("mt-2 text-2xl font-bold tabular-nums", c)}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">{hint}</p>}
    </div>
  );
}

/* ---- Gauge ---- */
export function Gauge({ value, tier, ciLow, ciHigh }: {
  value: number; tier?: string | null; ciLow?: number | null; ciHigh?: number | null;
}) {
  const v = Math.max(0, Math.min(1, value || 0));
  const R = 70;
  const C = Math.PI * R;
  const color = TIER_COLOR[tier || "Low"];
  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 180 105" className="w-52" role="img" aria-label={`Readmission risk ${pct(v)}`}>
        <path d="M20 90 A70 70 0 0 1 160 90" fill="none" stroke="currentColor" strokeOpacity="0.1" strokeWidth="14" strokeLinecap="round" />
        <path d="M20 90 A70 70 0 0 1 160 90" fill="none" stroke={color} strokeWidth="14" strokeLinecap="round"
          strokeDasharray={`${C * Math.min(v / 0.6, 1)} ${C}`} />
        <text x="90" y="80" textAnchor="middle" className="fill-current text-3xl font-bold">{pct(v)}</text>
        <text x="90" y="98" textAnchor="middle" className="fill-slate-400 text-[9px]">30-day readmission risk</text>
      </svg>
      <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
        <TierBadge tier={tier} />
        {ciLow != null && ciHigh != null && <span>range {pct(ciLow)} – {pct(ciHigh)}</span>}
      </div>
    </div>
  );
}

/* ---- Sparkline ---- */
export function Sparkline({ values, width = 120, height = 32, color = "#0d9488" }: {
  values: number[]; width?: number; height?: number; color?: string;
}) {
  if (values.length < 2) return <span className="text-xs text-slate-400">no history</span>;
  const max = Math.max(...values), min = Math.min(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * (width - 6) + 3},${height - 4 - ((v - min) / span) * (height - 8)}`);
  const last = pts[pts.length - 1].split(",");
  return (
    <svg width={width} height={height} aria-label="Risk trend">
      <polyline points={pts.join(" ")} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
      <circle cx={last[0]} cy={last[1]} r="3" fill={color} />
    </svg>
  );
}

/* ---- Modal ---- */
export function Modal({ open, onClose, title, children, wide }: {
  open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean;
}) {
  useEffect(() => {
    if (!open) return;
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm"
      onMouseDown={onClose} role="dialog" aria-modal="true" aria-label={title}>
      <div className={clsx("card max-h-[90vh] w-full overflow-auto shadow-2xl", wide ? "max-w-3xl" : "max-w-lg")}
        onMouseDown={(e) => e.stopPropagation()}>
        <header className="flex items-center justify-between border-b border-slate-100 px-5 py-4 dark:border-slate-800">
          <h3 className="font-semibold text-slate-800 dark:text-slate-100">{title}</h3>
          <button className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200 transition-colors" onClick={onClose} aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </header>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

/* ---- Tabs ---- */
export function Tabs({ tabs, value, onChange }: {
  tabs: { id: string; label: string }[]; value: string; onChange: (id: string) => void;
}) {
  return (
    <div className="no-print flex gap-0.5 overflow-x-auto rounded-xl bg-slate-100 p-1 dark:bg-slate-800" role="tablist">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)}
          className={clsx(
            "whitespace-nowrap rounded-lg px-4 py-2 text-sm font-medium transition-all",
            value === t.id
              ? "bg-white text-teal-700 shadow-sm dark:bg-slate-900 dark:text-teal-400"
              : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
          )}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

/* ---- Page header ---- */
export const PageHeader = ({ title, sub, action }: { title: string; sub?: string; action?: ReactNode }) => (
  <div className="mb-5 flex flex-wrap items-end justify-between gap-2">
    <div>
      <h1 className="text-xl font-bold text-slate-800 dark:text-slate-100">{title}</h1>
      {sub && <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">{sub}</p>}
    </div>
    {action}
  </div>
);
