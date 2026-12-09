import { Loader2 } from "lucide-react"
import { useEffect, useState } from "react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api } from "@/lib/api"

interface LoginResponse {
  ok: boolean
  need_mfa?: boolean
  valid?: boolean
  phone?: string
  account_key?: string
  message?: string
}

export function AccountLoginDialog({
  open,
  onOpenChange,
  onSuccess,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onSuccess: () => void
}) {
  const [step, setStep] = useState<"credentials" | "mfa">("credentials")
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [phone, setPhone] = useState("")
  const [code, setCode] = useState("")
  const [maskedPhone, setMaskedPhone] = useState("")
  const [error, setError] = useState("")
  const [pending, setPending] = useState(false)

  useEffect(() => {
    if (!open) {
      setStep("credentials")
      setUsername("")
      setPassword("")
      setPhone("")
      setCode("")
      setMaskedPhone("")
      setError("")
      setPending(false)
    }
  }, [open])

  async function sendCode(event: React.FormEvent) {
    event.preventDefault()
    setPending(true)
    setError("")
    try {
      const data = await api.post<LoginResponse>("/api/login/password/send", {
        username,
        password,
        phone,
      })
      if (data.need_mfa === false) {
        toast.success(data.message || "登录成功")
        onSuccess()
        onOpenChange(false)
        return
      }
      setMaskedPhone(data.phone || phone)
      setStep("mfa")
      toast.success(data.message || "验证码已发送")
    } catch (err) {
      setError(err instanceof Error ? err.message : "发送失败")
    } finally {
      setPending(false)
    }
  }

  async function submitCode(event: React.FormEvent) {
    event.preventDefault()
    setPending(true)
    setError("")
    try {
      const data = await api.post<LoginResponse>("/api/login/password/submit", {
        username,
        phone,
        code,
      })
      toast.success(data.message || "登录成功")
      onSuccess()
      onOpenChange(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : "登录失败")
    } finally {
      setPending(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{step === "credentials" ? "添加账号" : "短信验证"}</DialogTitle>
          <DialogDescription>
            {step === "credentials"
              ? "今日校园同款登录：学号 + 密码 + 短信 MFA。手机号可留空，由 CAS 自动识别。"
              : `验证码已发送至 ${maskedPhone || "CAS 绑定手机"}`}
          </DialogDescription>
        </DialogHeader>

        {step === "credentials" ? (
          <form onSubmit={sendCode} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="login-username">学号</Label>
              <Input
                id="login-username"
                autoComplete="off"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="请输入学号"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="login-password">密码</Label>
              <Input
                id="login-password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="统一身份认证密码"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="login-phone">绑定手机号（可留空）</Label>
              <Input
                id="login-phone"
                autoComplete="off"
                inputMode="numeric"
                maxLength={11}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="留空由 CAS 自动识别"
              />
            </div>
            {error ? <p className="text-sm text-destructive">{error}</p> : null}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
                取消
              </Button>
              <Button disabled={pending || !username || !password}>
                {pending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                发送验证码
              </Button>
            </DialogFooter>
          </form>
        ) : (
          <form onSubmit={submitCode} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="login-code">短信验证码</Label>
              <Input
                id="login-code"
                autoComplete="off"
                inputMode="numeric"
                maxLength={8}
                autoFocus
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="请输入验证码"
              />
            </div>
            {error ? <p className="text-sm text-destructive">{error}</p> : null}
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setStep("credentials")}>
                返回
              </Button>
              <Button disabled={pending || !code}>
                {pending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                登录并保存
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}
