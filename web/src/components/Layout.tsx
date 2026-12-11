import { Activity, FileText, LayoutDashboard, MessageSquare, Settings, type LucideIcon } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, type ReactNode } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useDocuments, useStats } from "@/lib/queries";
import { useI18n, type Key } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { cn } from "@/lib/utils";
import { Logo, LogoMark } from "./Logo";

const NAV: { to: string; key: Key; Icon: LucideIcon; end?: boolean }[] = [
  { to: "/", key: "nav.dashboard", Icon: LayoutDashboard, end: true }, { to: "/documents", key: "nav.documents", Icon: FileText },
  { to: "/assistant", key: "nav.assistant", Icon: MessageSquare }, { to: "/activity", key: "nav.activity", Icon: Activity }, { to: "/settings", key: "nav.settings", Icon: Settings },
];

/** Announces when background document processing finishes (works on every page). */
function DocumentWatcher() {
  const { data } = useDocuments();
  const { t } = useI18n();
  const toast = useToast();
  const qc = useQueryClient();
  const prev = useRef<Record<string, string> | null>(null);
  useEffect(() => {
    if (!data) return;
    const now = Object.fromEntries(data.map((d) => [d.id, d.status]));
    if (prev.current) {
      const finished = data.filter((d) => prev.current![d.id] === "processing" && d.status !== "processing");
      const ready = finished.filter((d) => d.status === "ready"), failed = finished.filter((d) => d.status === "failed");
      if (ready.length === 1) toast("success", t("docs.ready", { name: ready[0].name }));
      else if (ready.length > 1) toast("success", t("docs.ready_many", { count: ready.length }));
      for (const d of failed) toast("error", `${d.name}: ${d.error ?? ""}`);
      if (finished.length) for (const k of ["stats", "activity"]) qc.invalidateQueries({ queryKey: [k] });
    }
    prev.current = now;
  }, [data, t, toast, qc]);
  return null;
}

export function Layout() {
  const { t } = useI18n();
  const { data: stats } = useStats();
  return (
    <div className="min-h-dvh">
      <DocumentWatcher />
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[76px] flex-col border-r border-line bg-surface md:flex lg:w-64">
        <div className="flex h-16 items-center px-5 lg:px-6"><span className="lg:hidden"><LogoMark /></span><span className="hidden lg:block"><Logo /></span></div>
        <nav aria-label="Main" className="flex flex-1 flex-col gap-1 px-3 py-2">
          {NAV.map(({ to, key, Icon, end }) => (
            <NavLink key={to} to={to} end={end} title={t(key)} className={({ isActive }) => cn("group relative flex h-11 items-center gap-3 rounded-xl px-3.5 text-[15px] font-medium transition", isActive ? "bg-surface2 text-ink" : "text-muted hover:bg-surface2/70 hover:text-ink")}>
              {({ isActive }) => (<>
                {isActive && <span className="absolute -left-3 h-5 w-1 rounded-r bg-accent" />}
                <Icon className="h-5 w-5 shrink-0" /><span className="hidden lg:inline">{t(key)}</span>
              </>)}
            </NavLink>
          ))}
        </nav>
        {stats && (
          <div className="m-3 hidden rounded-xl bg-surface2 p-3 text-xs text-muted lg:block">
            <div className="flex items-center gap-2"><span className={cn("h-2 w-2 rounded-full", stats.ai_connected ? "bg-ok" : "bg-warn")} /><span className="font-medium text-ink">{stats.ai_connected ? t("ai.connected") : t("ai.basic")}</span></div>
            <p className="mt-1">{t("dash.stat.documents")}: {stats.documents.ready}</p>
          </div>
        )}
      </aside>
      <header className="sticky top-0 z-30 flex h-14 items-center border-b border-line bg-surface/90 px-4 backdrop-blur md:hidden"><Logo /></header>
      <main className="md:pl-[76px] lg:pl-64"><Outlet /></main>
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-surface/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden">
        {NAV.map(({ to, key, Icon, end }) => (
          <NavLink key={to} to={to} end={end} className={({ isActive }) => cn("flex h-16 flex-col items-center justify-center gap-1 text-[11px] font-medium", isActive ? "text-ink" : "text-muted")}>
            {({ isActive }) => (<><span className={cn("grid h-7 w-12 place-items-center rounded-full transition", isActive && "bg-accent-soft")}><Icon className="h-5 w-5" /></span><span className="max-w-full truncate px-1">{t(key)}</span></>)}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

export const Page = ({ children }: { children: ReactNode }) => <div className="mx-auto w-full max-w-6xl px-4 pb-28 pt-6 md:px-8 md:pb-12 md:pt-10">{children}</div>;
