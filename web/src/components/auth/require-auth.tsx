import { useQuery } from "@tanstack/react-query"
import { Loader2 } from "lucide-react"
import { Navigate, Outlet } from "react-router-dom"
import { panelSession } from "@/lib/api"

export function RequireAuth() {
  const { data, isLoading } = useQuery({
    queryKey: ["panel-session"],
    queryFn: panelSession,
    retry: false,
    staleTime: 0,
  })

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    )
  }
  if (!data) return <Navigate to="/login" replace />
  return <Outlet />
}
