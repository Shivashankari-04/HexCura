import { useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import {
  BarChart3, Brain, ClipboardList, FileClock, HeartPulse,
  LayoutDashboard, LogOut, Menu, Moon, PhoneCall,
  Scale, Search, Settings, ShieldCheck, Sun, Wifi, X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { API, getToken } from "../lib/api";
import { roleLabel, useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import CommandPalette from "./CommandPalette";

// Role-based navigation
const ALL_NAV = [
  { to: "/",          label: "Dashboard",       icon: LayoutDashboard, roles: ["clinician", "care_coordinator", "admin"] },
  { to: "/worklist",  label: "Worklist",         icon: ClipboardList,   roles: ["clinician", "care_coordinator", "admin"] },
  { to: "/reviews",   label: "Clinician Review", icon: ShieldCheck,     roles: ["clinician", "admin"] },
  { to: "/followups", label: "Follow-ups",        icon: PhoneCall,       roles: ["clinician", "care_coordinator", "admin"] },
  { to: "/capacity",  label: "Capacity & ROI",   icon: BarChart3,       roles: ["admin"] },
  { to: "/equity",    label: "Equity",            icon: Scale,           roles: ["admin"] },
  { to: "/audit",     label: "Audit Log",         icon: FileClock,       roles: ["admin"] },
  { to: "/model",     label: "Model Card",        icon: Brain,           roles: ["admin"] },
  { to: "/admin",     label: "Admin",             icon: Settings,        roles: ["admin"] },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [palette, setPalette] = useState(false);
  const [dark, setDark] = useState(document.documentElement.classList.contains("dark"));
  const [live, setLive] = useState(false);

  const nav = ALL_NAV.filter((n) => n.roles.includes(user?.role || ""));

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((p) => !p);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  useEffect(() => {
    const es = new EventSource(`${API}/events?token=${getToken()}`);
    es.onopen = () => setLive(true);
    es.onerror = () => setLive(false);
    es.onmessage = (m) => {
      try {
        const ev = JSON.parse(m.data);
        qc.invalidateQueries();
        if (ev.type === "risk_update" && ev.early_warning)
          toast("Early warning: a patient's risk rose after an update", "info");
        if (ev.type === "review")
          toast(`Clinician review recorded (${ev.decision})`, "info");
      } catch { /* ignore */ }
    };
    return () => es.close();
  }, [qc, toast]);

  const roleColor: Record<string, string> = {
    clinician: "bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300",
    care_coordinator: "bg-teal-100 text-teal-700 dark:bg-teal-900/40 dark:text-teal-300",
    admin: "bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300",
  };

  return (
    <div className="flex min-h-screen bg-stone-50 dark:bg-slate-950">
      {/* Sidebar */}
      <aside className={clsx(
        "no-print fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white transition-transform duration-200",
        "dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0",
        open ? "translate-x-0 shadow-2xl" : "-translate-x-full"
      )}>
        {/* Logo */}
        <div className="flex h-16 items-center justify-between px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white shadow-sm">
              <HeartPulse className="h-4.5 w-4.5" />
            </div>
            <span className="text-base font-bold text-slate-800 dark:text-slate-100">HexCura</span>
          </div>
          <button className="lg:hidden p-1 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800" onClick={() => setOpen(false)}>
            <X className="h-4 w-4 text-slate-500" />
          </button>
        </div>

        {/* User pill */}
        <div className="mx-4 mb-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 p-3">
          <p className="text-sm font-semibold text-slate-800 dark:text-slate-100 truncate">{user?.name}</p>
          <span className={clsx("mt-1 inline-block rounded-full px-2 py-0.5 text-[11px] font-medium", roleColor[user?.role || ""] || "bg-slate-100 text-slate-600")}>
            {roleLabel(user?.role || "")}
          </span>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3" aria-label="Main">
          <p className="section-label px-2 pb-1.5">Navigation</p>
          {nav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to} to={to} end={to === "/"} onClick={() => setOpen(false)}
              className={({ isActive }) => clsx(
                "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-teal-50 text-teal-700 dark:bg-teal-900/30 dark:text-teal-300"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Logout at bottom */}
        <div className="p-3 border-t border-slate-100 dark:border-slate-800">
          <button
            onClick={logout}
            className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-500 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/30 dark:hover:text-rose-400 transition-colors"
          >
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      </aside>

      {/* Overlay for mobile */}
      {open && <div className="fixed inset-0 z-30 bg-slate-950/40 backdrop-blur-sm lg:hidden" onClick={() => setOpen(false)} />}

      {/* Main content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="no-print sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-slate-200 bg-white/80 px-4 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
          <button className="btn lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
            <Menu className="h-4 w-4" />
          </button>
          <button
            className="flex flex-1 items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm text-slate-400 hover:border-slate-300 hover:bg-white sm:max-w-xs dark:border-slate-700 dark:bg-slate-800 dark:text-slate-500 dark:hover:bg-slate-700 transition-colors"
            onClick={() => setPalette(true)}
          >
            <Search className="h-3.5 w-3.5" />
            <span>Search patients…</span>
            <kbd className="ml-auto hidden rounded border border-slate-300 px-1 text-[10px] dark:border-slate-600 sm:block">Ctrl K</kbd>
          </button>

          <span className={clsx("hidden items-center gap-1 text-xs sm:flex", live ? "text-teal-600 dark:text-teal-400" : "text-slate-400")} title="Live updates">
            <Wifi className="h-3.5 w-3.5" />{live ? "Live" : "Offline"}
          </span>
          <button className="btn" onClick={() => setDark(!dark)} aria-label="Toggle theme">
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </header>

        {/* AI disclaimer banner */}
        <div className="no-print flex items-center justify-center gap-2 bg-amber-50 border-b border-amber-100 px-3 py-1.5 text-center text-xs text-amber-700 dark:bg-amber-950/40 dark:border-amber-900/50 dark:text-amber-400" role="note">
          AI-assisted decision support — clinician review required. Not a diagnostic tool.
        </div>

        <main className="mx-auto w-full max-w-7xl flex-1 p-5 lg:p-7">
          <Outlet />
        </main>
      </div>

      <CommandPalette open={palette} onClose={() => setPalette(false)} />
    </div>
  );
}
