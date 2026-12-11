import { AlertTriangle } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { Button } from "./Button";
export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-3 grid h-12 w-12 place-items-center rounded-2xl bg-bad/10 text-bad"><AlertTriangle className="h-5 w-5" /></div>
      <p className="max-w-sm text-sm text-muted">{message ?? t("err.load")}</p>
      {onRetry && <Button variant="secondary" size="sm" className="mt-4" onClick={onRetry}>{t("common.retry")}</Button>}
    </div>
  );
}
