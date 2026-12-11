import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { Spinner } from "@/components/ui/Spinner";
import { api, getAccessCode, setAccessCode } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { Logo } from "./Logo";

/** Shows an access-code screen only when the server has ACCESS_CODE configured. */
export function LoginGate({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: ["auth"], queryFn: api.authStatus, retry: 1 });
  const [authed, setAuthed] = useState(!!getAccessCode());
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { const h = () => { setAccessCode(""); setAuthed(false); }; window.addEventListener("rm:auth-required", h); return () => window.removeEventListener("rm:auth-required", h); }, []);

  if (isLoading) return <div className="grid h-dvh place-items-center"><Spinner className="h-6 w-6 text-muted" /></div>;
  if (isError) return <div className="grid h-dvh place-items-center"><ErrorState onRetry={() => refetch()} message={t("err.load")} /></div>;
  if (!data?.required || authed) return <>{children}</>;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError("");
    try { setAccessCode(code); await api.login(code); setAuthed(true); }
    catch { setAccessCode(""); setError(t("login.wrong")); } finally { setBusy(false); }
  };
  return (
    <div className="grid min-h-dvh place-items-center p-4">
      <Card className="w-full max-w-sm p-8 animate-fade-up">
        <Logo />
        <h1 className="mt-8 text-2xl font-semibold">{t("login.title")}</h1>
        <p className="mt-1 text-sm text-muted">{t("login.subtitle")}</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <input type="password" autoFocus value={code} onChange={(e) => setCode(e.target.value)} aria-label={t("login.code")} placeholder={t("login.code")} className="h-11 w-full rounded-xl border border-line bg-surface px-4 focus:border-accent" />
          {error && <p role="alert" className="text-sm text-bad">{error}</p>}
          <Button type="submit" className="w-full" size="lg" loading={busy} disabled={!code}>{t("login.submit")}</Button>
        </form>
      </Card>
    </div>
  );
}
