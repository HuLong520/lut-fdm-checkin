import { RefreshCw, Terminal } from "lucide-react"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Skeleton } from "@/components/ui/skeleton"
import { useLogs } from "@/hooks/use-data"
import { cn } from "@/lib/utils"

export function LogsPage() {
  const logs = useLogs()
  const rows = logs.data || []

  return (
    <div className="space-y-6">
      <PageHeader
        title="日志"
        description="服务端最近的签到、登录和通知记录。"
        actions={
          <Button variant="outline" onClick={() => logs.refetch()} disabled={logs.isFetching}>
            <RefreshCw className={cn("h-4 w-4", logs.isFetching && "animate-spin")} />
            刷新
          </Button>
        }
      />

      <Card className="overflow-hidden border-zinc-800 bg-zinc-950 text-zinc-100 shadow-sm">
        <CardHeader className="border-b border-zinc-800 px-4 py-3">
          <CardTitle className="flex items-center gap-2 text-sm font-medium text-zinc-300">
            <Terminal className="h-4 w-4" />
            fdm panel
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <ScrollArea className="h-[62vh]">
            <div className="space-y-1 p-4 font-mono text-xs leading-relaxed">
              {logs.isLoading ? (
                <div className="space-y-2">
                  {Array.from({ length: 8 }).map((_, index) => (
                    <Skeleton key={index} className="h-4 w-full bg-zinc-800" />
                  ))}
                </div>
              ) : rows.length ? (
                rows.map((row) => (
                  <div key={`${row.ts}-${row.message.slice(0, 12)}`} className="flex gap-3">
                    <span className="shrink-0 text-zinc-500">{row.time}</span>
                    <span
                      className={cn(
                        "w-10 shrink-0",
                        row.level === "ERROR" && "text-rose-400",
                        row.level === "WARN" && "text-amber-400",
                        row.level === "INFO" && "text-emerald-400",
                      )}
                    >
                      {row.level}
                    </span>
                    {row.phone ? <span className="shrink-0 text-zinc-500">{row.phone}</span> : null}
                    <span className="whitespace-pre-wrap break-all text-zinc-300">{row.message}</span>
                  </div>
                ))
              ) : (
                <div className="text-zinc-500">暂无日志</div>
              )}
            </div>
          </ScrollArea>
        </CardContent>
      </Card>
    </div>
  )
}
