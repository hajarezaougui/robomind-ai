import { cn } from "@/lib/utils";
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("h-9 w-9", className)} aria-hidden>
      <rect width="32" height="32" rx="9" className="fill-primary" />
      <g className="stroke-accent dark:stroke-primary-fg" strokeWidth="2.2" strokeLinecap="round" fill="none"><path d="M10 21l6-10 6 10" /><path d="M12.5 17h7" /></g>
      <circle cx="16" cy="9" r="2.2" className="fill-accent dark:fill-primary-fg" />
    </svg>
  );
}
export const Logo = () => (
  <div className="flex items-center gap-2.5">
    <LogoMark />
    <span className="font-display text-[1.35rem] font-semibold tracking-tight">RoboMind</span>
  </div>
);
