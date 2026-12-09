import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { TaskStatusBadge } from "@/components/shared/task-status-badge"
import { formatTime, formatWindow } from "@/lib/format"
import type { Task } from "@/lib/types"

export function TaskCard({
  task,
  pending,
  onSign,
}: {
  task: Task
  pending: boolean
  onSign: (task: Task) => void
}) {
  return (
    <Card className="xl:col-span-8">
      <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
        <div className="space-y-1">
          <CardTitle className="text-lg tracking-tight">{task.taskName}</CardTitle>
          <CardDescription>{task.senderUserName || "发起人未知"}</CardDescription>
        </div>
        <TaskStatusBadge task={task} />
      </CardHeader>
      <CardContent className="grid gap-3 sm:grid-cols-3">
        <Info label="任务时段" value={formatWindow(task.singleTaskBeginTime, task.singleTaskEndTime)} />
        <Info
          label="手机签到"
          value={task._phone_start ? `${formatTime(task._phone_start)} - ${formatTime(task._phone_end)}` : "—"}
        />
        <Info label="签到方式" value={task._gate === "gate" ? "门禁自动" : task._gate === "pending_gate" ? "等待同步" : "定位/拍照"} />
      </CardContent>
      <CardFooter className="justify-end">
        <Button disabled={!task._can_sign || pending} onClick={() => onSign(task)}>
          {pending
            ? "提交中…"
            : task._status === "已签"
              ? "已签到"
              : task._can_sign
                ? "立即签到"
                : "未到签到时间"}
        </Button>
      </CardFooter>
    </Card>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-3 py-2.5">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1 text-sm font-medium">{value}</div>
    </div>
  )
}
