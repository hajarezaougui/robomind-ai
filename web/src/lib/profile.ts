import { useState } from "react";
const KEY = "rm.name";
export function useName(): [string, (n: string) => void] {
  const [name, set] = useState(() => { try { return localStorage.getItem(KEY) ?? ""; } catch { return ""; } });
  return [name, (n: string) => { set(n); try { localStorage.setItem(KEY, n.trim()); } catch { /* ignore */ } }];
}
