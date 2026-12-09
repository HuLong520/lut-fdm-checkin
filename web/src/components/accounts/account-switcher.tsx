import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { useAccount } from "@/providers/account-provider"

export function AccountSwitcher() {
  const { accounts, currentKey, setCurrentKey } = useAccount()

  if (!accounts.length) {
    return <span className="text-sm text-muted-foreground">未添加账号</span>
  }

  return (
    <Select value={currentKey} onValueChange={setCurrentKey}>
      <SelectTrigger className="h-9 w-[190px] border-0 bg-muted/60 shadow-none focus:ring-1">
        <SelectValue placeholder="选择账号" />
      </SelectTrigger>
      <SelectContent>
        {accounts.map((account) => (
          <SelectItem key={account.phone} value={account.phone}>
            {account.label}
            {account.enabled ? "" : "（停用）"}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
