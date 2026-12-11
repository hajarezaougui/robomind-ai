import { AlertTriangle, FilePlus2, MessageCircle, Trash2, type LucideIcon } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import type { ActivityEvent } from "@/lib/types";
import { cn, timeAgo } from "@/lib/utils";

const ICON: Record<ActivityEvent["type"], { Icon: LucideIcon; tone: string }> = {
  question: { Icon: MessageCircle, tone: "bg-accent-soft text-ink" }, document_added: { Icon: FilePlus2, tone: "bg-ok/10 text-ok" },
  document_failed: { Icon: AlertTriangle, tone: "bg-bad/10 text-bad" }, document_removed: { Icon: Trash2, tone: "bg-surface2 text-muted" },
};

export function EventIcon({ type }: { type: ActivityEvent["type"] }) {
  const { Icon, tone } = ICON[type];
  return <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-full", tone)}><Icon className="h-4 w-4" /></span>;
}

export function EventText({ e }: { e: ActivityEvent }) {
  const { t, lang } = useI18n();
  return (
    <div className="min-w-0 flex-1">
      <p className="truncate text-sm font-medium">{e.title}</p>
      <p className="truncate text-xs text-muted">{t(`activity.event.${e.type}`)} · {timeAgo(e.ts, lang)}</p>
    </div>
  );
}
