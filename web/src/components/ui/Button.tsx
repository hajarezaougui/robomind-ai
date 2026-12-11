import { forwardRef, type ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/utils";
import { Spinner } from "./Spinner";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md" | "lg" | "icon";
const variants: Record<Variant, string> = {
  primary: "bg-primary text-primary-fg hover:opacity-90 shadow-card",
  secondary: "border border-line bg-surface text-ink hover:bg-surface2",
  ghost: "text-muted hover:bg-surface2 hover:text-ink",
  danger: "bg-bad text-white hover:opacity-90",
};
const sizes: Record<Size, string> = { sm: "h-8 px-3 text-sm", md: "h-10 px-4 text-sm", lg: "h-12 px-6 text-base", icon: "h-9 w-9" };

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> { variant?: Variant; size?: Size; loading?: boolean }
export const Button = forwardRef<HTMLButtonElement, Props>(({ className, variant = "primary", size = "md", loading, disabled, children, type = "button", ...p }, ref) => (
  <button ref={ref} type={type} disabled={disabled || loading} className={cn("inline-flex shrink-0 items-center justify-center gap-2 rounded-lg font-medium transition active:scale-[.98] disabled:pointer-events-none disabled:opacity-50", variants[variant], sizes[size], className)} {...p}>
    {loading && <Spinner className="h-4 w-4" />}
    {children}
  </button>
));
Button.displayName = "Button";
