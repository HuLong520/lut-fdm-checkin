import { MoreHorizontal, Plus, RefreshCw, Trash2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Switch } from "@/components/ui/switch"
import { api } from "@/lib/api"
import { formatTs } from "@/lib/format"
import { cn } from "@/lib/utils"
import { useAccount } from "@/providers/account-provider"
import { SessionBadge } from "@/components/shared/session-badge"

export function AccountManageDialog({
  open,
  onOpenChange,
  onAdd,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onAdd: () => void
}) {
  const { accounts, currentKey, setCurrentKey, refresh } = useAccount()

  async function toggle(phone: string, enabled: boolean) {
    try {
      await api.post(`/api/accounts/${encodeURIComponent(phone)}`, { enabled })
      refresh()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "操作失败")
    }
  }

  async function rename(phone: string, label: string) {
    const value = window.prompt("账号备注名", label)
    if (value === null) return
    try {
      await api.post(`/api/accounts/${encodeURIComponent(phone)}`, { label: value })
      refresh()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "改名失败")
    }
  }

  async function remove(phone: string) {
    if (!window.confirm(`确认删除账号 ${phone}？`)) return
    const photos = window.confirm("同时删除该账号的照片目录？取消则保留照片")
    try {
      await api.del(`/api/accounts/${encodeURIComponent(phone)}`, { photos })
      toast.success("账号已删除")
      refresh()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "删除失败")
    }
  }

  async function check(phone: string) {
    try {
      const data = await api.post<{ ok: boolean; message?: string; results?: unknown[] }>("/api/run", { phone })
      const results = data.results || []
      toast.success(results.length ? "检查完成" : "没有可签任务")
      refresh()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "检查失败")
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>账号管理</DialogTitle>
          <DialogDescription>每个账号拥有独立的 Cookie、照片目录和签到快照。</DialogDescription>
        </DialogHeader>

        <div className="space-y-2">
          {accounts.map((account) => (
            <div
              key={account.phone}
              className={cn(
                "flex flex-wrap items-center gap-3 rounded-lg border p-3",
                account.phone === currentKey && "border-primary/40 bg-primary/5",
              )}
            >
              <Switch
                checked={Boolean(account.enabled)}
                onCheckedChange={(value) => toggle(account.phone, value)}
                aria-label="启用账号"
              />
              <button
                className="min-w-0 flex-1 text-left"
                onClick={() => setCurrentKey(account.phone)}
              >
                <div className="truncate text-sm font-medium">{account.label}</div>
                <div className="truncate text-xs text-muted-foreground">
                  {account.username ? `学号 ${account.username}` : account.phone}
                  {account.last_check ? ` · 检查于 ${formatTs(account.last_check)}` : ""}
                </div>
              </button>
              <SessionBadge account={account} />
              <Button variant="outline" size="sm" onClick={() => check(account.phone)}>
                <RefreshCw className="h-3.5 w-3.5" />
                检查
              </Button>
              <Button variant="ghost" size="sm" onClick={() => rename(account.phone, account.label)}>
                <MoreHorizontal className="h-3.5 w-3.5" />
                改名
              </Button>
              <Button variant="ghost" size="icon" onClick={() => remove(account.phone)} aria-label="删除账号">
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </div>
          ))}
        </div>

        <Button variant="outline" onClick={onAdd}>
          <Plus className="h-4 w-4" />
          添加账号
        </Button>
      </DialogContent>
    </Dialog>
  )
}
