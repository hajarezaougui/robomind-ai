import { MessageSquare, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { useI18n } from "@/lib/i18n";
import { useConversations } from "@/lib/queries";
import { cn, timeAgo } from "@/lib/utils";

export function ConversationList({ activeId, onSelect, onNew, onDelete }: { activeId: string | null; onSelect: (id: string) => void; onNew: () => void; onDelete: (id: string, title: string) => void }) {
  const { t, lang } = useI18n();
  const { data, isLoading } = useConversations();
  return (
    <div className="flex h-full flex-col">
      <div className="p-3"><Button onClick={onNew} className="w-full"><Plus className="h-4 w-4" />{t("chat.new")}</Button></div>
      <p className="px-4 pb-2 pt-1 text-xs font-semibold uppercase tracking-wider text-muted">{t("chat.history")}</p>
      <ul className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
        {isLoading && [0, 1, 2].map((i) => <li key={i} className="px-2 py-2"><Skeleton className="h-4 w-4/5" /></li>)}
        {data?.length === 0 && <li className="px-3 py-6 text-center text-sm text-muted">{t("chat.nohistory")}</li>}
        {data?.map((c) => (
          <li key={c.id} className="group relative">
            <button onClick={() => onSelect(c.id)} aria-current={c.id === activeId} className={cn("flex w-full items-start gap-2.5 rounded-xl px-3 py-2.5 pr-10 text-left transition", c.id === activeId ? "bg-surface2" : "hover:bg-surface2/60")}>
              <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-muted" />
              <span className="min-w-0"><span className="block truncate text-sm font-medium">{c.title}</span><span className="block text-xs text-muted">{timeAgo(c.updated, lang)}</span></span>
            </button>
            <button aria-label={`${t("common.delete")} ${c.title}`} onClick={() => onDelete(c.id, c.title)} className="absolute right-2 top-2.5 rounded-lg p-1.5 text-muted opacity-0 transition hover:bg-bad/10 hover:text-bad focus:opacity-100 group-hover:opacity-100"><Trash2 className="h-3.5 w-3.5" /></button>
          </li>
        ))}
      </ul>
    </div>
  );
}
