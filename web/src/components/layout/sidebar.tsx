import { LayoutDashboard, ListChecks, Settings, Terminal } from "lucide-react"
import { NavLink } from "react-router-dom"
import { cn } from "@/lib/utils"

const nav = [
  { to: "/", label: "概览", icon: LayoutDashboard, end: true },
  { to: "/records", label: "签到记录", icon: ListChecks },
  { to: "/settings", label: "设置", icon: Settings },
  { to: "/logs", label: "日志", icon: Terminal },
]

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
      <div className="flex h-16 items-center gap-2 border-b border-sidebar-border px-6">
        <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary text-[13px] font-bold text-primary-foreground">
          F
        </div>
        <div>
          <div className="text-sm font-semibold leading-tight">辅导猫签到</div>
          <div className="text-[11px] text-muted-foreground">LUT Attendance</div>
        </div>
      </div>
      <nav className="flex-1 space-y-1 p-3">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                isActive
                  ? "bg-background font-medium text-foreground shadow-sm"
                  : "text-muted-foreground hover:bg-background/70 hover:text-foreground",
              )
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-sidebar-border p-4 text-[11px] leading-relaxed text-muted-foreground">
        每日 22:30 自动签到
        <br />
        22:20 后开放手机签到
      </div>
    </div>
  )
}
