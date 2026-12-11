import { ExternalLink, FileText } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Match, Source } from "@/lib/types";
import { useToast } from "@/lib/toast";
import { cn, fileKind } from "@/lib/utils";
import { DocIcon } from "./DocIcon";

export function MatchDots({ match }: { match: Match }) {
  const { t } = useI18n();
  const n = { strong: 3, good: 2, weak: 1 }[match];
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted" title={t(`match.${match}`)}>
      <span aria-hidden className="flex gap-0.5">{[1, 2, 3].map((i) => <span key={i} className={cn("h-1.5 w-1.5 rounded-full", i <= n ? "bg-accent" : "bg-line")} />)}</span>
      <span className="sr-only">{t(`match.${match}`)}</span>
    </span>
  );
}

export function SourceChip({ source, onOpen }: { source: Source; onOpen: () => void }) {
  const { t } = useI18n();
  return (
    <button onClick={onOpen} className={cn("group flex w-full items-center gap-3 rounded-xl border bg-surface px-3 py-2.5 text-left transition hover:border-accent hover:shadow-card", source.cited ? "border-accent/60" : "border-line")}>
      <span className={cn("grid h-6 w-6 shrink-0 place-items-center rounded-md text-xs font-semibold", source.cited ? "bg-accent text-[#14202e]" : "bg-surface2 text-muted")}>{source.number}</span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-medium">{source.doc_name}</span>
        <span className="block truncate text-xs text-muted">{source.page ? t("chat.page", { n: source.page }) : source.section || "—"}</span>
      </span>
      <MatchDots match={source.match} />
    </button>
  );
}

export function SourceDrawer({ source, onClose }: { source: Source | null; onClose: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const open = async () => {
    if (!source) return;
    setBusy(true);
    try { await api.openDocument(source.doc_id, source.page); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Dialog open={!!source} onOpenChange={(o) => !o && onClose()} side="right" title={source?.doc_name ?? ""} description={source ? (source.page ? t("chat.page", { n: source.page }) : t("chat.passage")) : undefined}>
      {source && (
        <div className="space-y-4">
          <div className="flex items-center gap-3"><DocIcon ext={fileKind(source.doc_name)} /><div className="min-w-0"><MatchDots match={source.match} />{source.cited && <p className="text-xs font-medium text-ink">{t("chat.cited")}</p>}</div></div>
          {source.section && <p className="text-xs font-semibold uppercase tracking-wide text-muted">{source.section}</p>}
          <blockquote className="whitespace-pre-wrap rounded-xl border-l-4 border-accent bg-surface2 px-4 py-3 text-sm leading-relaxed">{source.text}</blockquote>
          <Button variant="secondary" onClick={open} loading={busy} className="w-full"><ExternalLink className="h-4 w-4" />{t("chat.opendoc")}</Button>
        </div>
      )}
    </Dialog>
  );
}
export { FileText };
