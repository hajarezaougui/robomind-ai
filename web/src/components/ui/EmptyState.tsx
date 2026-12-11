import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
export function EmptyState({ icon: Icon, title, description, children }: { icon: LucideIcon; title: string; description?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center animate-fade-up">
      <div className="mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-accent-soft text-ink"><Icon className="h-6 w-6" /></div>
      <h3 className="text-lg font-semibold">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-sm text-muted">{description}</p>}
      {children && <div className="mt-5">{children}</div>}
    </div>
  );
}
