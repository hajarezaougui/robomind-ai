import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Link, Route, Routes } from "react-router-dom";
import { Layout, Page } from "@/components/Layout";
import { LoginGate } from "@/components/LoginGate";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { I18nProvider, useI18n } from "@/lib/i18n";
import { ThemeProvider } from "@/lib/theme";
import { ToastProvider } from "@/lib/toast";
import { Compass } from "lucide-react";
import Activity from "@/pages/Activity";
import Assistant from "@/pages/Assistant";
import Dashboard from "@/pages/Dashboard";
import Documents from "@/pages/Documents";
import Settings from "@/pages/Settings";

function NotFound() {
  const { t } = useI18n();
  return <Page><EmptyState icon={Compass} title={t("app.notfound")}><Link to="/"><Button>{t("app.home")}</Button></Link></EmptyState></Page>;
}

export const makeClient = () => new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 5000, refetchOnWindowFocus: true } } });

/** Router is supplied by the caller (BrowserRouter in production, MemoryRouter in tests). */
export function App({ client = makeClient() }: { client?: QueryClient }) {
  return (
    <QueryClientProvider client={client}>
      <I18nProvider><ThemeProvider><ToastProvider><LoginGate>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="documents" element={<Documents />} />
            <Route path="assistant" element={<Assistant />} />
            <Route path="activity" element={<Activity />} />
            <Route path="settings" element={<Settings />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </LoginGate></ToastProvider></ThemeProvider></I18nProvider>
    </QueryClientProvider>
  );
}
