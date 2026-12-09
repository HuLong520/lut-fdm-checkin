import { RefreshCw, Settings2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { SessionBadge } from "@/components/shared/session-badge"
import { formatTs } from "@/lib/format"
import type { Account } from "@/lib/types"

export function AccountStatusCard({
  account,
  checking,
  onCheck,
  onManage,
}: {
  account?: Account
  checking: boolean
  onCheck: () => void
  onManage: () => void
}) {
  return (
    <Card className="xl:col-span-4">
      <CardHeader>
        <CardTitle className="text-base">账号状态</CardTitle>
        <CardDescription>{account ? account.label : "尚未添加账号"}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {account ? (
          <>
            <div className="flex items-center justify-between gap-3">
              <SessionBadge account={account} />
              <span className="text-xs text-muted-foreground">
                {account.enabled ? "已启用" : "已停用"}
              </span>
            </div>
            <div className="space-y-2 text-sm">
              <Row label="学号" value={account.username || account.phone} />
              <Row
                label="CASTGC"
                value={account.castgc_expires ? formatTs(account.castgc_expires) : "当前会话"}
              />
              <Row
                label="最近检查"
                value={account.last_check ? formatTs(account.last_check) : "未检查"}
              />
            </div>
            {account.last_error ? (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-xs text-destructive">
                {account.last_error}
              </p>
            ) : null}
          </>
        ) : (
          <p className="text-sm text-muted-foreground">添加账号后才能查看签到状态。</p>
        )}
        <div className="flex gap-2">
          <Button className="flex-1" variant="outline" onClick={onCheck} disabled={!account || checking}>
            <RefreshCw className="h-4 w-4" />
            {checking ? "检查中…" : "检查会话"}
          </Button>
          <Button variant="ghost" onClick={onManage}>
            <Settings2 className="h-4 w-4" />
            管理
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-muted-foreground">{label}</span>
      <span className="truncate font-medium">{value}</span>
    </div>
  )
}
