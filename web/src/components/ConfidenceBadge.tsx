import { CheckCircle2, CircleAlert, CircleHelp, SearchX } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { useI18n } from "@/lib/i18n";
import type { Confidence } from "@/lib/types";

export function ConfidenceBadge({ label }: { label: Confidence }) {
  const { t } = useI18n();
  if (label === "n/a") return null;
  const cfg = {
    high: { tone: "ok", Icon: CheckCircle2, text: t("conf.high") }, medium: { tone: "warn", Icon: CircleHelp, text: t("conf.medium") },
    low: { tone: "bad", Icon: CircleAlert, text: t("conf.low") }, insufficient: { tone: "neutral", Icon: SearchX, text: t("conf.insufficient") },
  } as const;
  const { tone, Icon, text } = cfg[label];
  return <Badge tone={tone}><Icon className="h-3.5 w-3.5" />{text}</Badge>;
}
