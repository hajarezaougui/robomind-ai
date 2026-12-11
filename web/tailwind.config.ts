import type { Config } from "tailwindcss";

const c = (v: string) => `rgb(var(--${v}) / <alpha-value>)`;
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: { bg: c("bg"), surface: c("surface"), surface2: c("surface2"), ink: c("ink"), muted: c("muted"), line: c("line"),
        primary: c("primary"), "primary-fg": c("primary-fg"), accent: c("accent"), "accent-soft": c("accent-soft"),
        ok: c("ok"), warn: c("warn"), bad: c("bad") },
      fontFamily: { sans: ['"RM Dot"', '"Instrument Sans Variable"', "system-ui", "sans-serif"], display: ['"RM Dot"', '"Fraunces Variable"', "Georgia", "serif"] },
      boxShadow: { card: "0 1px 2px rgb(var(--shadow) / .06), 0 4px 16px -6px rgb(var(--shadow) / .10)", pop: "0 12px 40px -12px rgb(var(--shadow) / .35)" },
      keyframes: {
        fade: { from: { opacity: "0" }, to: { opacity: "1" } },
        "fade-up": { from: { opacity: "0", transform: "translateY(8px)" }, to: { opacity: "1", transform: "none" } },
        "slide-in": { from: { transform: "translateX(24px)", opacity: "0" }, to: { transform: "none", opacity: "1" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        "pulse-dot": { "0%,100%": { opacity: ".3" }, "50%": { opacity: "1" } },
      },
      animation: { fade: "fade .2s ease-out both", "fade-up": "fade-up .35s ease-out both", "slide-in": "slide-in .25s ease-out both", "pulse-dot": "pulse-dot 1.2s ease-in-out infinite" },
    },
  },
  plugins: [],
} satisfies Config;
