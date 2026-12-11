import { FileText, FileType2, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
const map: Record<string, { Icon: LucideIcon; tone: string }> = {
  pdf: { Icon: FileText, tone: "bg-bad/10 text-bad" }, docx: { Icon: FileType2, tone: "bg-primary/10 text-ink dark:bg-accent-soft" }, txt: { Icon: FileText, tone: "bg-surface2 text-muted" },
};
export function DocIcon({ ext, className }: { ext: string; className?: string }) {
  const { Icon, tone } = map[ext] ?? map.txt;
  return <div className={cn("grid h-10 w-10 shrink-0 place-items-center rounded-xl", tone, className)}><Icon className="h-5 w-5" /></div>;
}
