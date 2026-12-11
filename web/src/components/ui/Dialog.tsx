import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

interface Props { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children?: ReactNode; side?: "center" | "right"; className?: string }

export function Dialog({ open, onOpenChange, title, description, children, side = "center", className }: Props) {
  const { t } = useI18n();
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-ink/40 backdrop-blur-[2px] animate-fade" />
        <D.Content className={cn("fixed z-50 flex flex-col border border-line bg-surface shadow-pop focus:outline-none",
          side === "center" ? "left-1/2 top-1/2 max-h-[85dvh] w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl animate-fade-up"
                            : "inset-y-0 right-0 w-full max-w-md animate-slide-in sm:rounded-l-2xl", className)}>
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
            <div>
              <D.Title className="font-display text-lg font-semibold">{title}</D.Title>
              <D.Description className={cn("mt-1 text-sm text-muted", !description && "sr-only")}>{description ?? title}</D.Description>
            </div>
            <D.Close aria-label={t("common.close")} className="rounded-lg p-1.5 text-muted hover:bg-surface2 hover:text-ink"><X className="h-4 w-4" /></D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}

export function ConfirmDialog({ open, onOpenChange, title, body, confirmLabel, onConfirm, loading, children, disabled }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; body: string; confirmLabel: string; onConfirm: () => void; loading?: boolean; children?: ReactNode; disabled?: boolean;
}) {
  const { t } = useI18n();
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={title} description={body}>
      {children}
      <div className="mt-4 flex justify-end gap-2">
        <button className="h-10 rounded-lg px-4 text-sm font-medium text-muted hover:bg-surface2" onClick={() => onOpenChange(false)}>{t("common.cancel")}</button>
        <button disabled={loading || disabled} onClick={onConfirm} className="h-10 rounded-lg bg-bad px-4 text-sm font-medium text-white hover:opacity-90 disabled:opacity-50">{confirmLabel}</button>
      </div>
    </Dialog>
  );
}
