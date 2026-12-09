import { Download, Search } from "lucide-react"
import { useMemo, useState } from "react"
import { RecordDetailDialog } from "@/components/records/record-detail-dialog"
import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { RecordsTable, type RecordRow } from "@/components/records/records-table"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { useHistory } from "@/hooks/use-data"
import { monthNow } from "@/lib/format"
import type { SignRecord } from "@/lib/types"
import { useAccount } from "@/providers/account-provider"

export function RecordsPage() {
  const { account } = useAccount()
  const [month, setMonth] = useState(monthNow())
  const [status, setStatus] = useState("all")
  const [selected, setSelected] = useState<RecordRow | null>(null)
  const history = useHistory(account?.phone, month)

  const rows = useMemo<RecordRow[]>(() => {
    const stats = history.data?.stats
    const build = (items: SignRecord[] | undefined = [], label: string) =>
      items.map((item) => ({ ...item, status: label }))
    return [
      ...build(stats?.signedData, "已签"),
      ...build(stats?.unSignedData, "未签"),
      ...build(stats?.leaveData, "请假"),
    ].sort((a, b) => String(b.signDate).localeCompare(String(a.signDate)))
  }, [history.data])

  const filtered = status === "all" ? rows : rows.filter((row) => row.status === status)
  const stats = history.data?.stats
  const exportUrl = account
    ? `/api/history.csv?phone=${encodeURIComponent(account.phone)}&month=${encodeURIComponent(month)}`
    : "#"

  return (
    <div className="space-y-6">
      <PageHeader
        title="签到记录"
        description="按月查看签到结果，支持筛选和导出 CSV。"
        actions={
          <Button variant="outline" asChild disabled={!account}>
            <a href={exportUrl}>
              <Download className="h-4 w-4" />
              导出 CSV
            </a>
          </Button>
        }
      />

      {!account ? (
        <EmptyState title="还没有账号" description="先在概览页添加账号，再查看签到记录。" />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Input
              type="month"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
              className="w-[180px]"
            />
            <Select value={status} onValueChange={setStatus}>
              <SelectTrigger className="w-[130px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">全部状态</SelectItem>
                <SelectItem value="已签">已签</SelectItem>
                <SelectItem value="未签">未签</SelectItem>
                <SelectItem value="请假">请假</SelectItem>
              </SelectContent>
            </Select>
            <div className="ml-auto flex items-center gap-2 text-sm text-muted-foreground">
              <Search className="h-4 w-4" />
              共 {stats?.totalSignNum ?? 0} 条 · 已签 {stats?.signNum ?? 0} · 未签 {stats?.unSignNum ?? 0}
            </div>
          </div>

          {history.isLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 6 }).map((_, index) => (
                <Skeleton key={index} className="h-12 w-full" />
              ))}
            </div>
          ) : (
            <RecordsTable rows={filtered} onRowClick={setSelected} />
          )}
          <RecordDetailDialog
            open={Boolean(selected)}
            onOpenChange={(open) => !open && setSelected(null)}
            phone={account.phone}
            record={selected}
          />
        </>
      )}
    </div>
  )
}
