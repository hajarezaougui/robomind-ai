import { ArrowRight, FileCheck2, HardDrive, History, MessagesSquare, MessageSquarePlus, Sparkles, UploadCloud, type LucideIcon } from "lucide-react";
import { Link } from "react-router-dom";
import { EventIcon, EventText } from "@/components/EventRow";
import { Page } from "@/components/Layout";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useI18n } from "@/lib/i18n";
import { useName } from "@/lib/profile";
import { formatSize } from "@/lib/utils";
import { useActivity, useConversations, useDocuments, useStats } from "@/lib/queries";

function Stat({ icon: Icon, label, value, loading }: { icon: LucideIcon; label: string; value?: string | number; loading: boolean }) {
  return (
    <Card className="p-5 animate-fade-up">
      <div className="mb-4 grid h-10 w-10 place-items-center rounded-xl bg-accent-soft text-ink"><Icon className="h-5 w-5" /></div>
      {loading ? <Skeleton className="h-8 w-16" /> : <p className="font-display text-3xl font-semibold tabular-nums">{value}</p>}
      <p className="mt-1 text-sm text-muted">{label}</p>
    </Card>
  );
}

function Action({ to, icon: Icon, title, desc }: { to: string; icon: LucideIcon; title: string; desc: string }) {
  return (
    <Link to={to} className="group flex items-center gap-4 rounded-2xl border border-line bg-surface p-4 shadow-card transition hover:-translate-y-0.5 hover:border-accent">
      <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-primary text-primary-fg"><Icon className="h-5 w-5" /></span>
      <span className="min-w-0 flex-1"><span className="block font-medium">{title}</span><span className="block truncate text-sm text-muted">{desc}</span></span>
      <ArrowRight className="h-4 w-4 text-muted transition group-hover:translate-x-1 group-hover:text-ink" />
    </Link>
  );
}

export default function Dashboard() {
  const { t } = useI18n();
  const [name] = useName();
  const stats = useStats(), docs = useDocuments(), activity = useActivity(6), convs = useConversations();
  const h = new Date().getHours();
  const greeting = t(h < 12 ? "dash.greeting.morning" : h < 18 ? "dash.greeting.afternoon" : "dash.greeting.evening");
  const s = stats.data;
  const total = docs.data?.length ?? 0;
  const processing = docs.data?.filter((d) => d.status === "processing").length ?? 0;
  const last = convs.data?.[0];

  return (
    <Page>
      <div className="mb-8 animate-fade-up">
        <h1 className="text-3xl font-semibold sm:text-4xl">{greeting}{name ? `, ${name}` : ""}</h1>
        <p className="mt-2 max-w-2xl text-[15px] text-muted">{t("dash.subtitle")}</p>
        {processing > 0 && <p className="mt-3 inline-flex items-center gap-2 rounded-full bg-accent-soft px-3 py-1 text-sm"><Sparkles className="h-4 w-4" />{t("dash.processing", { count: processing })}</p>}
      </div>

      {stats.isError ? <Card><ErrorState onRetry={() => stats.refetch()} /></Card> : (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
          <Stat icon={FileCheck2} label={t("dash.stat.documents")} value={s?.documents.ready} loading={stats.isLoading} />
          <Stat icon={HardDrive} label={t("dash.stat.library")} value={s ? formatSize(s.library_kb) : undefined} loading={stats.isLoading} />
          <Stat icon={MessagesSquare} label={t("dash.stat.questions")} value={s?.questions} loading={stats.isLoading} />
          <Stat icon={History} label={t("dash.stat.conversations")} value={s?.conversations} loading={stats.isLoading} />
        </div>
      )}

      {docs.isSuccess && total === 0 && (
        <Card className="mt-6 p-6 animate-fade-up">
          <h2 className="text-xl font-semibold">{t("dash.onboard.title")}</h2>
          <ol className="mt-5 grid gap-5 sm:grid-cols-3">
            {([1, 2, 3] as const).map((n) => (
              <li key={n} className="flex gap-3">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-accent font-semibold text-[#14202e]">{n}</span>
                <div><p className="font-medium">{t(`dash.onboard.${n}`)}</p><p className="mt-0.5 text-sm text-muted">{t(`dash.onboard.${n}.desc`)}</p></div>
              </li>
            ))}
          </ol>
        </Card>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-5">
        <section className="min-w-0 lg:col-span-2">
          <h2 className="mb-3 text-lg font-semibold">{t("dash.quick.title")}</h2>
          <div className="space-y-3">
            <Action to="/documents" icon={UploadCloud} title={t("dash.quick.upload")} desc={t("dash.quick.upload.desc")} />
            <Action to="/assistant" icon={MessageSquarePlus} title={t("dash.quick.ask")} desc={t("dash.quick.ask.desc")} />
            {last && <Action to={`/assistant?c=${last.id}`} icon={History} title={t("dash.quick.resume")} desc={last.title} />}
          </div>
        </section>
        <section className="min-w-0 lg:col-span-3">
          <div className="mb-3 flex items-center justify-between"><h2 className="text-lg font-semibold">{t("dash.recent.title")}</h2><Link to="/activity" className="text-sm font-medium text-muted hover:text-ink">{t("common.viewAll")}</Link></div>
          <Card className="divide-y divide-line">
            {activity.isLoading && [0, 1, 2].map((i) => <div key={i} className="flex items-center gap-3 p-4"><Skeleton className="h-9 w-9 rounded-full" /><div className="flex-1 space-y-2"><Skeleton className="h-3.5 w-2/3" /><Skeleton className="h-3 w-1/3" /></div></div>)}
            {activity.isError && <ErrorState onRetry={() => activity.refetch()} />}
            {activity.data?.length === 0 && <p className="px-5 py-10 text-center text-sm text-muted">{t("dash.recent.empty")}</p>}
            {activity.data?.map((e) => (
              <Link key={e.id} to={e.conversation_id ? `/assistant?c=${e.conversation_id}` : "/documents"} className="flex items-center gap-3 p-4 transition hover:bg-surface2/60"><EventIcon type={e.type} /><EventText e={e} /></Link>
            ))}
          </Card>
        </section>
      </div>
    </Page>
  );
}
