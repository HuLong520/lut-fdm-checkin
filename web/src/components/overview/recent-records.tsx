import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Skeleton } from "@/components/ui/skeleton"
import type { MonthStats } from "@/lib/types"

export function RecentRecords({
  stats,
  loading,
  onSelect,
}: {
  stats?: MonthStats
  loading: boolean
  onSelect?: (row: any) => void
}) {
  const rows = [
    ...(stats?.signedData || []).map((row) => ({ ...row, status: "已签" })),
    ...(stats?.unSignedData || []).map((row) => ({ ...row, status: "未签" })),
    ...(stats?.leaveData || []).map((row) => ({ ...row, status: "请假" })),
  ]
    .sort((a, b) => String(b.signDate).localeCompare(String(a.signDate)))
    .slice(0, 5)

  return (
    <Card className="xl:col-span-8">
      <CardHeader>
        <CardTitle className="text-base">最近签到记录</CardTitle>
        <CardDescription>本月签到状态概览</CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-2">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="h-9 w-full" />
            ))}
          </div>
        ) : rows.length ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>日期</TableHead>
                <TableHead>状态</TableHead>
                <TableHead className="hidden sm:table-cell">任务</TableHead>
                <TableHead>迟到</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((row) => {
                const signed = (row.status || "已签") === "已签"
                return (
                  <TableRow
                    key={`${row.signDate}-${row.signInstanceWid || row.taskName}`}
                    className={onSelect ? "cursor-pointer" : undefined}
                    onClick={() => onSelect?.(row)}
                  >
                    <TableCell className="whitespace-nowrap">{row.signDate}</TableCell>
                    <TableCell>
                      <Badge variant={signed ? "success" : "warning"}>{signed ? "已签" : "未签"}</Badge>
                    </TableCell>
                    <TableCell className="hidden max-w-[280px] truncate sm:table-cell">
                      {row.taskName}
                    </TableCell>
                    <TableCell>{row.late ?? 0}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        ) : (
          <p className="py-8 text-center text-sm text-muted-foreground">本月还没有签到记录。</p>
        )}
      </CardContent>
    </Card>
  )
}
