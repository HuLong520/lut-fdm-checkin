import { LogOut, Menu } from "lucide-react"
import { useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { Outlet, useNavigate } from "react-router-dom"
import { AccountSwitcher } from "@/components/accounts/account-switcher"
import { SessionBadge } from "@/components/shared/session-badge"
import { ThemeToggle } from "@/components/layout/theme-toggle"
import { Sidebar } from "@/components/layout/sidebar"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent } from "@/components/ui/sheet"
import { panelLogout } from "@/lib/api"
import { useAccount } from "@/providers/account-provider"

export function AppShell() {
  const [open, setOpen] = useState(false)
  const { account } = useAccount()
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  async function logout() {
    await panelLogout()
    queryClient.clear()
    navigate("/login", { replace: true })
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 border-r border-sidebar-border lg:block">
        <Sidebar />
      </aside>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" className="w-72 p-0">
          <Sidebar onNavigate={() => setOpen(false)} />
        </SheetContent>
      </Sheet>

      <div className="lg:pl-60">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/80 px-4 backdrop-blur lg:px-8">
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-label="打开导航"
            onClick={() => setOpen(true)}
          >
            <Menu className="h-5 w-5" />
          </Button>
          <AccountSwitcher />
          <div className="hidden sm:block">
            <SessionBadge account={account} />
          </div>
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">退出</span>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1280px] p-4 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
