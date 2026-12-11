import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { Page } from "@/components/Layout";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Segmented } from "@/components/ui/Segmented";
import { Skeleton } from "@/components/ui/Skeleton";
import { api, getAccessCode, setAccessCode } from "@/lib/api";
import { useI18n, type LangPref } from "@/lib/i18n";
import { useName } from "@/lib/profile";
import { useSettings } from "@/lib/queries";
import { useTheme, type ThemePref } from "@/lib/theme";
import { useToast } from "@/lib/toast";
import type { AppSettings } from "@/lib/types";

const Section = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="mb-8"><h2 className="mb-3 text-lg font-semibold">{title}</h2><Card className="divide-y divide-line">{children}</Card></section>
);
const Row = ({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) => (
  <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between"><div className="max-w-md"><p className="font-medium">{label}</p>{hint && <p className="mt-0.5 text-sm text-muted">{hint}</p>}</div><div>{children}</div></div>
);

export default function Settings() {
  const { t, pref, setPref } = useI18n();
  const theme = useTheme();
  const toast = useToast();
  const qc = useQueryClient();
  const [name, setName] = useName();
  const { data, isLoading, isError, refetch } = useSettings();
  const [danger, setDanger] = useState<null | "chats" | "docs">(null);
  const [typed, setTyped] = useState("");

  const save = useMutation({
    mutationFn: (s: Partial<Pick<AppSettings, "answer_language" | "detail" | "max_sources">>) => api.saveSettings(s),
    onSuccess: (d) => { qc.setQueryData(["settings"], d); toast("success", t("common.saved")); },
    onError: (e: Error) => toast("error", e.message),
  });
  const wipe = useMutation({
    mutationFn: () => (danger === "docs" ? api.deleteAllDocuments() : api.deleteAllConversations()),
    onSuccess: () => { toast("success", t("settings.cleared")); for (const k of ["documents", "conversations", "stats", "activity"]) qc.invalidateQueries({ queryKey: [k] }); close(); },
    onError: (e: Error) => { toast("error", e.message); close(); },
  });
  const close = () => { setDanger(null); setTyped(""); };
  const { data: auth } = useQuery({ queryKey: ["auth"], queryFn: api.authStatus });
  const word = t("settings.confirm.word");

  return (
    <Page>
      <PageHeader title={t("settings.title")} subtitle={t("settings.subtitle")} />
      <div className="max-w-3xl">
        <Section title={t("settings.profile")}>
          <Row label={t("settings.name")} hint={t("settings.name.hint")}>
            <input value={name} onChange={(e) => setName(e.target.value.slice(0, 40))} placeholder={t("settings.name.ph")} aria-label={t("settings.name")} className="h-10 w-full rounded-xl border border-line bg-surface px-3.5 text-sm placeholder:text-muted focus:border-accent sm:w-56" />
          </Row>
        </Section>

        <Section title={t("settings.appearance")}>
          <Row label={t("settings.theme")}><Segmented label={t("settings.theme")} value={theme.pref} onChange={(v: ThemePref) => theme.setPref(v)} options={[{ value: "light", label: t("theme.light") }, { value: "dark", label: t("theme.dark") }, { value: "system", label: t("theme.system") }]} /></Row>
          <Row label={t("settings.language")}><Segmented label={t("settings.language")} value={pref} onChange={(v: LangPref) => setPref(v)} options={[{ value: "auto", label: t("lang.auto") }, { value: "en", label: t("lang.en") }, { value: "fr", label: t("lang.fr") }]} /></Row>
        </Section>

        <Section title={t("settings.assistant")}>
          {isLoading && <div className="space-y-4 p-5"><Skeleton className="h-10" /><Skeleton className="h-10" /><Skeleton className="h-10" /></div>}
          {isError && <ErrorState onRetry={() => refetch()} />}
          {data && (<>
            <Row label={t("settings.answerlang")} hint={t("settings.answerlang.hint")}><Segmented label={t("settings.answerlang")} value={data.answer_language} onChange={(v) => save.mutate({ answer_language: v })} options={[{ value: "auto", label: t("lang.auto") }, { value: "en", label: t("lang.en") }, { value: "fr", label: t("lang.fr") }]} /></Row>
            <Row label={t("settings.detail")}><Segmented label={t("settings.detail")} value={data.detail} onChange={(v) => save.mutate({ detail: v })} options={[{ value: "concise", label: t("detail.concise") }, { value: "balanced", label: t("detail.balanced") }, { value: "detailed", label: t("detail.detailed") }]} /></Row>
            <Row label={t("settings.sources")} hint={t("settings.sources.hint")}><Segmented label={t("settings.sources")} value={data.max_sources} onChange={(v) => save.mutate({ max_sources: v })} options={[3, 5, 8].map((n) => ({ value: n as 3 | 5 | 8, label: String(n) }))} /></Row>
          </>)}
        </Section>

        <Section title={t("settings.data")}>
          <Row label={t("settings.clearchats")} hint={t("settings.clearchats.desc")}><Button variant="secondary" onClick={() => setDanger("chats")}>{t("common.delete")}</Button></Row>
          <Row label={t("settings.cleardocs")} hint={t("settings.cleardocs.desc")}><Button variant="secondary" className="text-bad" onClick={() => setDanger("docs")}>{t("common.delete")}</Button></Row>
        </Section>

        <Section title={t("settings.about")}>
          <Row label={t("settings.ai")} hint={data && !data.ai_connected ? t("ai.basic.hint") : undefined}>{data && <Badge tone={data.ai_connected ? "ok" : "warn"}>{data.ai_connected ? t("ai.connected") : t("ai.basic")}</Badge>}</Row>
          <Row label={t("settings.version")}><span className="text-sm text-muted">{data?.version ?? "—"}</span></Row>
          {auth?.required && getAccessCode() && <Row label={t("settings.access")}><Button variant="secondary" onClick={() => { setAccessCode(""); window.location.reload(); }}>{t("settings.signout")}</Button></Row>}
        </Section>
      </div>

      <ConfirmDialog open={!!danger} onOpenChange={(o) => !o && close()} title={danger === "docs" ? t("settings.cleardocs") : t("settings.clearchats")} body={danger === "docs" ? t("settings.cleardocs.desc") : t("settings.clearchats.desc")}
        confirmLabel={t("common.delete")} loading={wipe.isPending} disabled={typed.trim().toUpperCase() !== word} onConfirm={() => wipe.mutate()}>
        <label className="mt-3 block text-sm text-muted">{t("settings.confirm.type", { word })}
          <input value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" aria-label={t("settings.confirm.type", { word })} className="mt-2 h-10 w-full rounded-xl border border-line bg-surface px-3.5 text-ink focus:border-accent" />
        </label>
      </ConfirmDialog>
    </Page>
  );
}
