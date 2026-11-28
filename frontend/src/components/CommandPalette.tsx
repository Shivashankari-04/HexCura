import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { TierBadge } from "./ui";

const PAGES = [
  ["Dashboard", "/"], ["Worklist", "/worklist"], ["Clinician review queue", "/reviews"], ["Follow-up tracker", "/followups"],
  ["Capacity & ROI", "/capacity"], ["Equity & fairness", "/equity"], ["Audit log", "/audit"], ["Model card", "/model"], ["Admin", "/admin"],
];

export default function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [idx, setIdx] = useState(0);
  const nav = useNavigate();
  const ref = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(q), 200);
    return () => clearTimeout(t);
  }, [q]);
  useEffect(() => {
    if (open) {
      setQ("");
      setIdx(0);
      setTimeout(() => ref.current?.focus(), 30);
    }
  }, [open]);

  const patients = useQuery({ queryKey: ["palette", debounced], enabled: open && debounced.length >= 2, queryFn: () => api(`/patients?q=${encodeURIComponent(debounced)}&limit=6`) });
  const pages = PAGES.filter(([l]) => l.toLowerCase().includes(q.toLowerCase()));
  const items: { label: string; to: string; tier?: string; sub?: string }[] = [
    ...pages.map(([label, to]) => ({ label, to })),
    ...(patients.data?.items || []).map((p: any) => ({ label: p.name, to: `/patients/${p.id}`, tier: p.tier, sub: `${p.mrn} - ${p.department}` })),
  ];
  const go = (to: string) => {
    nav(to);
    onClose();
  };
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center bg-slate-950/50 p-4 pt-24" onMouseDown={onClose} role="dialog" aria-modal="true" aria-label="Command palette">
      <div className="card w-full max-w-lg overflow-hidden" onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-slate-200 px-3 dark:border-slate-800">
          <Search className="h-4 w-4 text-slate-400" />
          <input ref={ref} value={q} onChange={(e) => { setQ(e.target.value); setIdx(0); }} placeholder="Type a page, patient name or MRN..." className="w-full bg-transparent py-3 text-sm outline-none"
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              if (e.key === "ArrowDown") { e.preventDefault(); setIdx((i) => Math.min(i + 1, items.length - 1)); }
              if (e.key === "ArrowUp") { e.preventDefault(); setIdx((i) => Math.max(i - 1, 0)); }
              if (e.key === "Enter" && items[idx]) go(items[idx].to);
            }} />
        </div>
        <ul className="max-h-80 overflow-auto p-1">
          {items.length === 0 && <li className="p-4 text-center text-sm text-slate-500">No results</li>}
          {items.map((it, i) => (
            <li key={it.to + it.label}>
              <button className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm ${i === idx ? "bg-brand-50 dark:bg-brand-900/40" : ""}`} onMouseEnter={() => setIdx(i)} onClick={() => go(it.to)}>
                <span>{it.label}{it.sub && <span className="ml-2 text-xs text-slate-500">{it.sub}</span>}</span>
                {it.tier && <TierBadge tier={it.tier} />}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
