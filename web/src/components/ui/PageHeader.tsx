import type { ReactNode } from "react";
export const PageHeader = ({ title, subtitle, children }: { title: string; subtitle?: string; children?: ReactNode }) => (
  <div className="mb-6 flex flex-wrap items-end justify-between gap-4 animate-fade-up">
    <div>
      <h1 className="text-3xl font-semibold sm:text-[2rem]">{title}</h1>
      {subtitle && <p className="mt-1.5 max-w-2xl text-[15px] text-muted">{subtitle}</p>}
    </div>
    {children}
  </div>
);
