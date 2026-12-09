import { Loader2 } from "lucide-react"
import { lazy, Suspense } from "react"
import { Navigate, Route, Routes } from "react-router-dom"
import { RequireAuth } from "@/components/auth/require-auth"
import { AppShell } from "@/components/layout/app-shell"
import { AccountProvider } from "@/providers/account-provider"

const LoginPage = lazy(() => import("@/pages/login-page").then((m) => ({ default: m.LoginPage })))
const OverviewPage = lazy(() => import("@/pages/overview-page").then((m) => ({ default: m.OverviewPage })))
const RecordsPage = lazy(() => import("@/pages/records-page").then((m) => ({ default: m.RecordsPage })))
const SettingsPage = lazy(() => import("@/pages/settings-page").then((m) => ({ default: m.SettingsPage })))
const LogsPage = lazy(() => import("@/pages/logs-page").then((m) => ({ default: m.LogsPage })))

function AuthenticatedLayout() {
  return (
    <AccountProvider>
      <AppShell />
    </AccountProvider>
  )
}

export default function App() {
  return (
    <Suspense
      fallback={
        <div className="flex h-screen items-center justify-center bg-background">
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
        </div>
      }
    >
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<RequireAuth />}>
          <Route element={<AuthenticatedLayout />}>
            <Route index element={<OverviewPage />} />
            <Route path="records" element={<RecordsPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="logs" element={<LogsPage />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
