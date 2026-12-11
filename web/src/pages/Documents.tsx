import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, ExternalLink, FileSearch, MessageSquare, Search, Trash2, UploadCloud, X } from "lucide-react";
import { useMemo, useRef, useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { DocIcon } from "@/components/DocIcon";
import { Page } from "@/components/Layout";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Skeleton } from "@/components/ui/Skeleton";
import { Spinner } from "@/components/ui/Spinner";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useDocuments } from "@/lib/queries";
import { useToast } from "@/lib/toast";
import type { Doc, DocStatus } from "@/lib/types";
import { cn, formatSize, timeAgo, uid } from "@/lib/utils";

const MAX_MB = 25, ALLOWED = ["pdf", "docx", "txt"];
interface UploadItem { id: string; name: string; progress: number; error?: string }
type Filter = "all" | DocStatus;

function StatusBadge({ status }: { status: DocStatus }) {
  const { t } = useI18n();
  if (status === "ready") return <Badge tone="ok"><CheckCircle2 className="h-3.5 w-3.5" />{t("docs.status.ready")}</Badge>;
  if (status === "processing") return <Badge tone="accent"><Spinner className="h-3.5 w-3.5" />{t("docs.status.processing")}</Badge>;
  return <Badge tone="bad"><AlertCircle className="h-3.5 w-3.5" />{t("docs.status.failed")}</Badge>;
}

export default function Documents() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const qc = useQueryClient();
  const { data, isLoading, isError, refetch } = useDocuments();
  const [drag, setDrag] = useState(false);
  const [queue, setQueue] = useState<UploadItem[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [toDelete, setToDelete] = useState<Doc | null>(null);
  const input = useRef<HTMLInputElement>(null);

  const del = useMutation({
    mutationFn: (id: string) => api.deleteDocument(id),
    onSuccess: () => { toast("success", t("docs.deleted")); setToDelete(null); qc.invalidateQueries({ queryKey: ["documents"] }); qc.invalidateQueries({ queryKey: ["stats"] }); qc.invalidateQueries({ queryKey: ["activity"] }); },
    onError: (e: Error) => { toast("error", e.message); setToDelete(null); },
  });

  async function upload(files: File[]) {
    const valid: File[] = [];
    for (const f of files) {
      const ext = f.name.split(".").pop()?.toLowerCase() ?? "";
      if (!ALLOWED.includes(ext)) toast("error", t("docs.upload.type", { name: f.name }));
      else if (f.size === 0) toast("error", t("docs.upload.empty", { name: f.name }));
      else if (f.size > MAX_MB * 1024 * 1024) toast("error", t("docs.upload.size", { name: f.name, mb: MAX_MB }));
      else valid.push(f);
    }
    const items = valid.map((f) => ({ id: uid(), name: f.name, progress: 0 }));
    setQueue((q) => [...q, ...items]);
    let accepted = 0;
    await Promise.all(valid.map(async (f, i) => {
      const id = items[i].id;
      try {
        const r = await api.uploadFile(f, (p) => setQueue((q) => q.map((x) => (x.id === id ? { ...x, progress: p } : x))));
        if (r.accepted) { accepted++; setQueue((q) => q.filter((x) => x.id !== id)); }
        else setQueue((q) => q.map((x) => (x.id === id ? { ...x, error: r.error ?? t("docs.upload.error") } : x)));
      } catch (e) { setQueue((q) => q.map((x) => (x.id === id ? { ...x, error: (e as Error).message } : x))); }
    }));
    if (accepted) { toast("success", t("docs.added", { count: accepted })); qc.invalidateQueries({ queryKey: ["documents"] }); qc.invalidateQueries({ queryKey: ["stats"] }); }
  }

  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); void upload([...e.dataTransfer.files]); };
  const counts = useMemo(() => ({ all: data?.length ?? 0, ready: data?.filter((d) => d.status === "ready").length ?? 0, processing: data?.filter((d) => d.status === "processing").length ?? 0, failed: data?.filter((d) => d.status === "failed").length ?? 0 }), [data]);
  const shown = useMemo(() => (data ?? []).filter((d) => (filter === "all" || d.status === filter) && d.name.toLowerCase().includes(query.trim().toLowerCase())), [data, filter, query]);
  const open = (d: Doc) => api.openDocument(d.id).catch((e: Error) => toast("error", e.message));

  return (
    <Page>
      <PageHeader title={t("docs.title")} subtitle={t("docs.subtitle")} />

      <div role="button" tabIndex={0} aria-label={t("docs.drop.title")}
        onClick={() => input.current?.click()} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
        className={cn("flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition", drag ? "scale-[1.01] border-accent bg-accent-soft" : "border-line bg-surface hover:border-accent/70")}>
        <div className={cn("mb-4 grid h-14 w-14 place-items-center rounded-2xl transition", drag ? "bg-accent text-[#14202e]" : "bg-accent-soft text-ink")}><UploadCloud className="h-6 w-6" /></div>
        <p className="text-lg font-semibold">{drag ? t("docs.drop.active") : t("docs.drop.title")}</p>
        <p className="mt-1 text-sm text-muted">{t("docs.drop.hint", { mb: MAX_MB })}</p>
        <Button variant="secondary" className="mt-5" tabIndex={-1}>{t("docs.browse")}</Button>
        <input ref={input} data-testid="file-input" type="file" multiple hidden accept=".pdf,.docx,.txt" onClick={(e) => e.stopPropagation()}
          onChange={(e) => { void upload([...(e.target.files ?? [])]); e.target.value = ""; }} />
      </div>

      {queue.length > 0 && (
        <ul className="mt-4 space-y-2" aria-label={t("docs.uploading")}>
          {queue.map((q) => (
            <li key={q.id} className="flex items-center gap-3 rounded-xl border border-line bg-surface px-4 py-3 animate-fade-up">
              {q.error ? <AlertCircle className="h-5 w-5 shrink-0 text-bad" /> : <Spinner className="h-5 w-5 shrink-0 text-muted" />}
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{q.name}</p>
                {q.error ? <p role="alert" className="text-xs text-bad">{q.error}</p> : <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-surface2"><div className="h-full rounded-full bg-accent transition-all" style={{ width: `${q.progress}%` }} /></div>}
              </div>
              {q.error && <button aria-label={t("common.close")} onClick={() => setQueue((x) => x.filter((i) => i.id !== q.id))} className="rounded-lg p-1.5 text-muted hover:bg-surface2"><X className="h-4 w-4" /></button>}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("docs.search")} aria-label={t("docs.search")}
            className="h-10 w-full rounded-xl border border-line bg-surface pl-10 pr-9 text-sm placeholder:text-muted focus:border-accent" />
          {query && <button aria-label={t("common.close")} onClick={() => setQuery("")} className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-muted hover:text-ink"><X className="h-3.5 w-3.5" /></button>}
        </div>
        <div className="flex flex-wrap gap-1.5" role="group">
          {(["all", "ready", "processing", "failed"] as const).filter((f) => f === "all" || counts[f] > 0 || filter === f).map((f) => (
            <button key={f} aria-pressed={filter === f} onClick={() => setFilter(f)} className={cn("rounded-full border px-3 py-1.5 text-sm font-medium transition", filter === f ? "border-primary bg-primary text-primary-fg" : "border-line bg-surface text-muted hover:text-ink")}>
              {t(`docs.filter.${f}`)} <span className="opacity-60">{counts[f]}</span>
            </button>
          ))}
        </div>
      </div>

      <Card className="mt-4 overflow-hidden">
        {isLoading && [0, 1, 2].map((i) => <div key={i} className="flex items-center gap-4 border-b border-line p-4 last:border-0"><Skeleton className="h-10 w-10 rounded-xl" /><div className="flex-1 space-y-2"><Skeleton className="h-4 w-1/2" /><Skeleton className="h-3 w-1/4" /></div></div>)}
        {isError && <ErrorState onRetry={() => refetch()} />}
        {data && data.length === 0 && <EmptyState icon={FileSearch} title={t("docs.empty.title")} description={t("docs.empty.desc")}><Button onClick={() => input.current?.click()}><UploadCloud className="h-4 w-4" />{t("docs.browse")}</Button></EmptyState>}
        {data && data.length > 0 && shown.length === 0 && <EmptyState icon={Search} title={t("docs.noresults", { query })} />}
        {shown.length > 0 && (
          <ul className="divide-y divide-line">
            {shown.map((d) => (
              <li key={d.id} className="relative flex flex-wrap items-center gap-x-4 gap-y-3 p-4 animate-fade-up sm:flex-nowrap">
                <DocIcon ext={d.ext} />
                <div className="min-w-0 flex-1 basis-48">
                  <p className="truncate font-medium" title={d.name}>{d.name}</p>
                  <p className="mt-0.5 text-xs text-muted">{formatSize(d.size_kb)}{d.pages > 0 && ` · ${t("docs.pages", { count: d.pages })}`} · {timeAgo(d.uploaded_at, lang)}</p>
                  {d.status === "failed" && d.error && <p role="alert" className="mt-1 text-xs text-bad">{d.error}</p>}
                </div>
                <StatusBadge status={d.status} />
                <div className="ml-auto flex items-center gap-1">
                  {d.status === "ready" && (<>
                    <Link to={`/assistant?doc=${d.id}`}><Button variant="secondary" size="sm"><MessageSquare className="h-4 w-4" /><span className="hidden sm:inline">{t("docs.action.ask")}</span></Button></Link>
                    <Button variant="ghost" size="icon" aria-label={t("docs.action.open")} title={t("docs.action.open")} onClick={() => void open(d)}><ExternalLink className="h-4 w-4" /></Button>
                  </>)}
                  <Button variant="ghost" size="icon" aria-label={`${t("docs.action.delete")} ${d.name}`} title={t("docs.action.delete")} disabled={d.status === "processing"} onClick={() => setToDelete(d)}><Trash2 className="h-4 w-4" /></Button>
                </div>
                {d.status === "processing" && <div className="absolute inset-x-0 bottom-0 h-0.5 overflow-hidden bg-surface2"><div className="skeleton h-full w-full !bg-accent/40" /></div>}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={t("docs.delete.title")} body={t("docs.delete.body", { name: toDelete?.name ?? "" })}
        confirmLabel={t("common.delete")} loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete.id)} />
    </Page>
  );
}
