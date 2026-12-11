import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...a: ClassValue[]) => twMerge(clsx(a));

export function formatSize(kb: number): string {
  if (kb < 1) return "<1 KB";
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(kb < 10240 ? 1 : 0)} MB`;
}

/** Parses the server's UTC ISO timestamps (which carry no 'Z' suffix issues: they are written with +00:00). */
export const toDate = (iso: string) => new Date(iso);

export function timeAgo(iso: string, locale: string, now = Date.now()): string {
  const s = Math.round((toDate(iso).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  const abs = Math.abs(s);
  if (abs < 45) return rtf.format(0, "second");
  if (abs < 3600) return rtf.format(Math.round(s / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(s / 3600), "hour");
  if (abs < 86400 * 30) return rtf.format(Math.round(s / 86400), "day");
  return toDate(iso).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });
}

export function dayLabel(iso: string, locale: string, labels: { today: string; yesterday: string }, now = new Date()): string {
  const d = toDate(iso);
  const start = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(now) - start(d)) / 86400000);
  if (diff === 0) return labels.today;
  if (diff === 1) return labels.yesterday;
  return d.toLocaleDateString(locale, { weekday: "long", day: "numeric", month: "long" });
}

export const fileKind = (name: string) => (name.split(".").pop() ?? "").toLowerCase();
export const uid = () => Math.random().toString(36).slice(2, 10);

/** Turns "[1]" / "[1][2]" in an answer into markdown links "#cite-1" so they can render as clickable chips. */
export function linkifyCitations(text: string, max: number): string {
  return text.replace(/\[(\d{1,2})\](?!\()/g, (m, n) => (+n >= 1 && +n <= max ? `[${n}](#cite-${n})` : m));
}
