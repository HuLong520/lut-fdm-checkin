import { useMutation, useQueryClient } from "@tanstack/react-query"
import { CalendarPlus, RefreshCw, UserPlus } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { AccountLoginDialog } from "@/components/accounts/account-login-dialog"
import { AccountManageDialog } from "@/components/accounts/account-manage-dialog"
import { AccountStatusCard } from "@/components/overview/account-status-card"
import { LastSignCard } from "@/components/overview/last-sign-card"
import { RecentRecords } from "@/components/overview/recent-records"
import { RecordDetailDialog } from "@/components/records/record-detail-dialog"
import { TaskCard } from "@/components/overview/task-card"
import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { api } from "@/lib/api"
import { monthNow } from "@/lib/format"
import type { SignRecord, Task } from "@/lib/types"
import { useHistory, useLastSign, useTasks } from "@/hooks/use-data"
import { useAccount } from "@/providers/account-provider"

export function OverviewPage() {
  const { account, isLoading: accountsLoading } = useAccount()
  const queryClient = useQueryClient()
  const [loginOpen, setLoginOpen] = useState(false)
  const [manageOpen, setManageOpen] = useState(false)
  const [selectedRecord, setSelectedRecord] = useState<(SignRecord & { status?: string }) | null>(null)
  const tasksQuery = useTasks(account?.phone)
  const lastQuery = useLastSign(account?.phone)
  const historyQuery = useHistory(account?.phone, monthNow())

  const refreshAll = () => {
    void queryClient.invalidateQueries()
  }

  const signMutation = useMutation({
    mutationFn: (task: Task) =>
      api.post<{ ok: boolean; result?: { message?: string }; error?: string }>("/api/sign", {
        phone: account?.phone,
        signInstanceWid: task.signInstanceWid,
        signWid: task.signWid,
      }),
    onSuccess: (data) => {
      toast.success(data.result?.message || "签到成功")
    },
    onError: (error) => {
      toast.error(error instanceof Error ? error.message : "签到失败")
    },
    onSettled: refreshAll,
  })

  const runMutation = useMutation({
    mutationFn: () => api.post<{ ok: boolean; message?: string; results?: unknown[] }>("/api/run", { phone: account?.phone }),
    onSuccess: (data) => {
      toast.success((data.results?.length || 0) > 0 ? "检查完成" : "当前没有可签任务")
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "检查失败"),
    onSettled: refreshAll,
  })

  const runAllMutation = useMutation({
    mutationFn: () => api.post<{ ok: boolean; results?: unknown[] }>("/api/run_all", {}),
    onSuccess: (data) => toast.success(`已检查 ${data.results?.length || 0} 个账号`),
    onError: (error) => toast.error(error instanceof Error ? error.message : "全部检查失败"),
    onSettled: refreshAll,
  })

  const tasks = tasksQuery.data || []

  return (
    <div className="space-y-6">
      <PageHeader
        title="概览"
        description="查看今天的查寝任务、账号状态和签到结果。"
        actions={
          <>
            <Button variant="outline" onClick={() => setLoginOpen(true)}>
              <UserPlus className="h-4 w-4" />
              添加账号
            </Button>
            <Button variant="outline" onClick={() => runAllMutation.mutate()} disabled={runAllMutation.isPending}>
              <CalendarPlus className="h-4 w-4" />
              全部检查
            </Button>
            <Button onClick={() => runMutation.mutate()} disabled={!account || runMutation.isPending}>
              <RefreshCw className="h-4 w-4" />
              {runMutation.isPending ? "检查中…" : "立即签到"}
            </Button>
          </>
        }
      />

      {!accountsLoading && !account ? (
        <EmptyState
          title="还没有账号"
          description="使用学号、密码和短信验证码添加一个账号，成功后会自动保存 10 年 CASTGC。"
          action={<Button onClick={() => setLoginOpen(true)}>添加账号</Button>}
        />
      ) : (
        <div className="grid gap-4 xl:grid-cols-12">
          {tasks.length ? (
            tasks.map((task) => (
              <TaskCard
                key={`${task.signInstanceWid}-${task.signWid}`}
                task={task}
                pending={signMutation.isPending}
                onSign={(value) => signMutation.mutate(value)}
              />
            ))
          ) : (
            <Card className="xl:col-span-8">
              <CardContent className="py-10 text-center text-sm text-muted-foreground">
                {tasksQuery.isLoading ? "正在加载今日任务…" : "今天还没有查寝任务。"}
              </CardContent>
            </Card>
          )}

          <AccountStatusCard
            account={account}
            checking={runMutation.isPending}
            onCheck={() => runMutation.mutate()}
            onManage={() => setManageOpen(true)}
          />
          <LastSignCard last={lastQuery.data} loading={lastQuery.isLoading} />
          <RecentRecords
            stats={historyQuery.data?.stats}
            loading={historyQuery.isLoading}
            onSelect={setSelectedRecord}
          />
        </div>
      )}

      <AccountLoginDialog
        open={loginOpen}
        onOpenChange={setLoginOpen}
        onSuccess={() => {
          void queryClient.invalidateQueries({ queryKey: ["accounts"] })
          refreshAll()
        }}
      />
      <AccountManageDialog
        open={manageOpen}
        onOpenChange={setManageOpen}
        onAdd={() => {
          setManageOpen(false)
          setLoginOpen(true)
        }}
      />
      <RecordDetailDialog
        open={Boolean(selectedRecord)}
        onOpenChange={(open) => !open && setSelectedRecord(null)}
        phone={account?.phone}
        record={selectedRecord}
      />
    </div>
  )
}
