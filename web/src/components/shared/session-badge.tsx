import { Badge } from "@/components/ui/badge"
import { formatTs, isExpired } from "@/lib/format"
import type { Account } from "@/lib/types"

export function SessionBadge({ account }: { account?: Account }) {
  if (!account?.castgc_present) return <Badge variant="destructive">未登录</Badge>
  if (isExpired(account.castgc_expires)) return <Badge variant="destructive">登录已过期</Badge>
  if (account.castgc_expires) {
    return <Badge variant="success">登录有效至 {formatTs(account.castgc_expires)}</Badge>
  }
  return <Badge variant="warning">仅当前会话</Badge>
}
