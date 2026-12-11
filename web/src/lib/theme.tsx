import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type ThemePref = "light" | "dark" | "system";
const Ctx = createContext<{ pref: ThemePref; setPref: (p: ThemePref) => void }>({ pref: "system", setPref: () => {} });

const read = (): ThemePref => { try { return (localStorage.getItem("rm.theme") as ThemePref) || "system"; } catch { return "system"; } };

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [pref, setPrefState] = useState<ThemePref>(read);
  useEffect(() => {
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    const apply = () => document.documentElement.classList.toggle("dark", pref === "dark" || (pref === "system" && !!mq?.matches));
    apply();
    mq?.addEventListener?.("change", apply);
    return () => mq?.removeEventListener?.("change", apply);
  }, [pref]);
  const setPref = (p: ThemePref) => { try { localStorage.setItem("rm.theme", p); } catch { /* ignore */ } setPrefState(p); };
  return <Ctx.Provider value={{ pref, setPref }}>{children}</Ctx.Provider>;
}
export const useTheme = () => useContext(Ctx);
