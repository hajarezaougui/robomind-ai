import { Check, Lightbulb, MessageSquareText, PenLine, Search, SearchX, ShieldCheck, Smile, type LucideIcon } from "lucide-react";
import { Spinner } from "@/components/ui/Spinner";
import { useI18n, type TFn } from "@/lib/i18n";
import type { Step, StepKey } from "@/lib/types";
import { cn } from "@/lib/utils";

const ICONS: Record<StepKey, LucideIcon> = { understand: MessageSquareText, search: Search, analyze: Lightbulb, write: PenLine, verify: ShieldCheck, not_found: SearchX, reply: Smile };
/** Backend agent names → plain-language step keys. */
export const NODE_TO_KEY: Record<string, StepKey> = { supervisor: "understand", rag: "search", analysis: "analyze", technical: "write", verification: "verify", insufficient: "not_found", smalltalk: "reply", general: "write" };

export interface Item { key: StepKey; state: "active" | "done"; detail?: string }

export function describe(step: Step, t: TFn): string | undefined {
  if (step.key === "search") return step.found === false || !step.passages ? t("step.none") : `${t("step.found", { count: step.passages })} ${t("step.in", { count: step.documents ?? 1 })}`;
  if (step.key === "verify" && step.checked) return t("step.verified", { confirmed: step.confirmed ?? 0, checked: step.checked });
  if (step.key === "write" && step.revised) return t("step.revised");
  return undefined;
}
export const fromSteps = (steps: Step[], t: TFn): Item[] => steps.map((s) => ({ key: s.key, state: "done", detail: describe(s, t) }));

export function StepTimeline({ items, compact }: { items: Item[]; compact?: boolean }) {
  const { t } = useI18n();
  return (
    <ol aria-label="progress" className={cn("flex flex-col gap-0 sm:flex-row sm:gap-2", compact && "text-[13px]")}>
      {items.map((it, i) => {
        const Icon = ICONS[it.key];
        return (
          <li key={i} className="relative flex flex-1 gap-3 pb-4 last:pb-0 sm:flex-col sm:gap-2 sm:pb-0 animate-fade-up">
            {i < items.length - 1 && <span aria-hidden className="absolute left-[17px] top-9 h-[calc(100%-1.5rem)] w-px bg-line sm:left-9 sm:top-[17px] sm:h-px sm:w-[calc(100%-2.5rem)]" />}
            <span className={cn("relative z-10 grid h-9 w-9 shrink-0 place-items-center rounded-full border transition", it.state === "done" ? "border-accent bg-accent-soft text-ink" : "border-line bg-surface text-muted")}>
              {it.state === "active" ? <Spinner className="h-4 w-4" /> : <Icon className="h-4 w-4" />}
              {it.state === "done" && <Check className="absolute -bottom-1 -right-1 h-3.5 w-3.5 rounded-full bg-ok p-0.5 text-white" />}
            </span>
            <div className="min-w-0 pt-1 sm:pt-0">
              <p className={cn("font-medium leading-tight", it.state === "active" && "text-muted")}>{t(`step.${it.key}.${it.state === "active" ? "live" : "done"}`)}</p>
              {it.detail && <p className="mt-0.5 text-xs text-muted">{it.detail}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
