import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, History, MessageSquare, Trash2, Activity as ActivityIcon } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { EventIcon, EventText } from "@/components/EventRow";
import { Page } from "@/components/Layout";
import { fromSteps, StepTimeline } from "@/components/StepTimeline";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Skeleton } from "@/components/ui/Skeleton";
import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useActivity, useConversations } from "@/lib/queries";
import { useToast } from "@/lib/toast";
import type { ActivityEvent } from "@/lib/types";
import { cn, dayLabel, timeAgo } from "@/lib/utils";

function Event({ e }: { e: ActivityEvent }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const expandable = e.type === "question" && !!e.steps?.length;
  return (
    <li className="p-4 animate-fade-up">
      <div className="flex items-center gap-3">
        <EventIcon type={e.type} /><EventText e={e} />
        {e.type === "question" && e.confidence_label && <span className="hidden sm:block"><ConfidenceBadge label={e.confidence_label} /></span>}
        {expandable && <Button variant="ghost" size="sm" aria-expanded={open} onClick={() => setOpen(!open)}><ChevronDown className={cn("h-4 w-4 transition", open && "rotate-180")} /><span className="hidden sm:inline">{open ? t("activity.hide") : t("activity.how")}</span></Button>}
      </div>
      {e.type === "document_failed" && e.error && <p className="ml-12 mt-1 text-xs text-bad">{e.error}</p>}
      {open && e.steps && (
        <div className="ml-0 mt-4 rounded-xl border border-line bg-bg p-4 sm:ml-12">
          <StepTimeline items={fromSteps(e.steps, t)} compact />
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3 text-xs text-muted">
            {e.latency_ms !== undefined && <Badge>{t("activity.took", { seconds: (e.latency_ms / 1000).toFixed(1) })}</Badge>}
            {!!e.documents?.length && <span>{t("activity.used", { docs: e.documents.join(", ") })}</span>}
            {e.conversation_id && <Link to={`/assistant?c=${e.conversation_id}`} className="ml-auto font-medium text-ink hover:underline">{t("activity.open")} →</Link>}
          </div>
        </div>
      )}
    </li>
  );
}

function Timeline() {
  const { t, lang } = useI18n();
  const [filter, setFilter] = useState<"all" | "question" | "document">("all");
  const [limit, setLimit] = useState(30);
  const { data, isLoading, isError, refetch, isFetching } = useActivity(limit, filter === "all" ? undefined : filter);
  const groups: { label: string; items: ActivityEvent[] }[] = [];
  for (const e of data ?? []) {
    const label = dayLabel(e.ts, lang, { today: t("time.today"), yesterday: t("time.yesterday") });
    const g = groups[groups.length - 1];
    if (g?.label === label) g.items.push(e); else groups.push({ label, items: [e] });
  }
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-1.5" role="group">
        {(["all", "question", "document"] as const).map((f) => (
          <button key={f} aria-pressed={filter === f} onClick={() => { setFilter(f); setLimit(30); }} className={cn("rounded-full border px-3.5 py-1.5 text-sm font-medium transition", filter === f ? "border-primary bg-primary text-primary-fg" : "border-line bg-surface text-muted hover:text-ink")}>{t(`activity.filter.${f}`)}</button>
        ))}
      </div>
      {isLoading && <Card className="divide-y divide-line">{[0, 1, 2, 3].map((i) => <div key={i} className="flex items-center gap-3 p-4"><Skeleton className="h-9 w-9 rounded-full" /><div className="flex-1 space-y-2"><Skeleton className="h-3.5 w-1/2" /><Skeleton className="h-3 w-1/4" /></div></div>)}</Card>}
      {isError && <Card><ErrorState onRetry={() => refetch()} /></Card>}
      {data?.length === 0 && <Card><EmptyState icon={ActivityIcon} title={t("activity.empty.title")} description={t("activity.empty.desc")} /></Card>}
      {groups.map((g) => (
        <section key={g.label} className="mb-6">
          <h2 className="mb-2 font-sans text-xs font-semibold uppercase tracking-wider text-muted">{g.label}</h2>
          <Card><ul className="divide-y divide-line">{g.items.map((e) => <Event key={e.id} e={e} />)}</ul></Card>
        </section>
      ))}
      {data && data.length >= limit && <div className="text-center"><Button variant="secondary" loading={isFetching} onClick={() => setLimit(limit + 30)}>{t("common.loadMore")}</Button></div>}
    </>
  );
}

function Conversations() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const qc = useQueryClient();
  const { data, isLoading, isError, refetch } = useConversations();
  const [target, setTarget] = useState<{ id: string; title: string } | null>(null);
  const del = useMutation({
    mutationFn: (id: string) => api.deleteConversation(id),
    onSuccess: () => { toast("success", t("chat.deleted")); setTarget(null); for (const k of ["conversations", "stats"]) qc.invalidateQueries({ queryKey: [k] }); },
    onError: (e: Error) => { toast("error", e.message); setTarget(null); },
  });
  return (
    <>
      {isLoading && <Card className="divide-y divide-line">{[0, 1, 2].map((i) => <div key={i} className="p-4"><Skeleton className="h-4 w-2/3" /></div>)}</Card>}
      {isError && <Card><ErrorState onRetry={() => refetch()} /></Card>}
      {data?.length === 0 && <Card><EmptyState icon={History} title={t("activity.conv.empty.title")} description={t("activity.conv.empty.desc")}><Link to="/assistant"><Button>{t("nav.assistant")}</Button></Link></EmptyState></Card>}
      {!!data?.length && (
        <Card><ul className="divide-y divide-line">
          {data.map((c) => (
            <li key={c.id} className="flex items-center gap-3 p-4 animate-fade-up">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-accent-soft"><MessageSquare className="h-4 w-4" /></span>
              <Link to={`/assistant?c=${c.id}`} className="min-w-0 flex-1 hover:underline"><p className="truncate text-sm font-medium">{c.title}</p><p className="text-xs text-muted">{t("activity.messages", { count: c.messages })} · {timeAgo(c.updated, lang)}</p></Link>
              <Button variant="ghost" size="icon" aria-label={`${t("common.delete")} ${c.title}`} onClick={() => setTarget({ id: c.id, title: c.title })}><Trash2 className="h-4 w-4" /></Button>
            </li>
          ))}
        </ul></Card>
      )}
      <ConfirmDialog open={!!target} onOpenChange={(o) => !o && setTarget(null)} title={t("chat.delete.title")} body={`${target?.title ?? ""} — ${t("chat.delete.body")}`} confirmLabel={t("common.delete")} loading={del.isPending} onConfirm={() => target && del.mutate(target.id)} />
    </>
  );
}

export default function Activity() {
  const { t } = useI18n();
  const [tab, setTab] = useState<"timeline" | "conversations">("timeline");
  return (
    <Page>
      <PageHeader title={t("activity.title")} subtitle={t("activity.subtitle")} />
      <div role="tablist" className="mb-6 inline-flex rounded-xl bg-surface2 p-1">
        {(["timeline", "conversations"] as const).map((k) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-lg px-4 py-1.5 text-sm font-medium transition", tab === k ? "bg-surface text-ink shadow-card" : "text-muted hover:text-ink")}>{t(`activity.tab.${k}`)}</button>
        ))}
      </div>
      {tab === "timeline" ? <Timeline /> : <Conversations />}
    </Page>
  );
}
