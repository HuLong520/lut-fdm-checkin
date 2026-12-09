import { Badge } from "@/components/ui/badge"
import type { Task } from "@/lib/types"

export function TaskStatusBadge({ task }: { task: Task }) {
  const label = task._display_status || task._status
  const variant = label.includes("已签")
    ? "success"
    : label === "未签" || task._gate === "pending_gate"
      ? "warning"
      : task._can_sign
        ? "warning"
        : "muted"
  return <Badge variant={variant}>{label}</Badge>
}
