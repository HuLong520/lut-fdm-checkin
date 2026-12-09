import { useMutation, useQueryClient } from "@tanstack/react-query"
import { ImagePlus, Loader2, Send, Timer, Wand2 } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { toast } from "sonner"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { usePhotos, useSettings } from "@/hooks/use-data"
import { api } from "@/lib/api"
import { useAccount } from "@/providers/account-provider"

type FormState = Record<string, string>

export function SettingsPage() {
  const { account } = useAccount()
  const settingsQuery = useSettings()
  const photosQuery = usePhotos(account?.phone)
  const queryClient = useQueryClient()
  const [form, setForm] = useState<FormState>({})
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (settingsQuery.data) {
      setForm({
        ...Object.fromEntries(Object.entries(settingsQuery.data).map(([key, value]) => [key, String(value ?? "")])),
        pushplus_token: "",
      })
    }
  }, [settingsQuery.data])

  const set = (key: string, value: string) => setForm((prev) => ({ ...prev, [key]: value }))
  const enabled = (key: string) => form[key] === "1"

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload: Record<string, string> = { ...form }
      if (!payload.pushplus_token) delete payload.pushplus_token
      return api.post("/api/settings", payload)
    },
    onSuccess: () => {
      toast.success("设置已保存")
      void queryClient.invalidateQueries({ queryKey: ["settings"] })
    },
    onError: (error) => toast.error(error instanceof Error ? error.message : "保存失败"),
  })

  const testMutation = useMutation({
    mutationFn: () => api.post("/api/notify/test", {}),
    onSuccess: () => toast.success("测试通知已发送"),
    onError: (error) => toast.error(error instanceof Error ? error.message : "发送失败"),
  })

  const schedulerTestMutation = useMutation({
    mutationFn: () => api.post<{ run_at: string }>("/api/scheduler/test-push", {}),
    onSuccess: (data) => toast.success(`已安排，${data.run_at} 由定时任务发送`),
    onError: (error) => toast.error(error instanceof Error ? error.message : "安排失败"),
  })

  async function uploadPhoto(file?: File) {
    if (!file || !account) return
    const body = new FormData()
    body.append("file", file)
    body.append("phone", account.phone)
    try {
      await api.post("/api/photos", body)
      toast.success("照片已上传")
      void queryClient.invalidateQueries({ queryKey: ["photos"] })
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "上传失败")
    } finally {
      if (fileRef.current) fileRef.current.value = ""
    }
  }

  async function autoPhoto() {
    if (!account) return
    try {
      const data = await api.post<{ ok: boolean; meta?: { source_date?: string } }>("/api/photos/auto", {
        phone: account.phone,
      })
      toast.success(`已沿用 ${data.meta?.source_date || "历史"} 的照片`)
      void queryClient.invalidateQueries({ queryKey: ["photos"] })
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "获取历史照片失败")
    }
  }

  const saveButton = (
    <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
      {saveMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
      保存设置
    </Button>
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="设置"
        description="分组调整签到坐标、照片、通知和调度参数。"
        actions={saveButton}
      />

      <Tabs defaultValue="basic" className="space-y-6">
        <TabsList className="grid w-full max-w-md grid-cols-3">
          <TabsTrigger value="basic">基础</TabsTrigger>
          <TabsTrigger value="notify">通知</TabsTrigger>
          <TabsTrigger value="advanced">高级</TabsTrigger>
        </TabsList>

        <TabsContent value="basic" className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">签到坐标</CardTitle>
              <CardDescription>优先复用历史手动坐标，找不到才使用默认值。</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <Field label="默认经度">
                <Input value={form.default_lng || ""} onChange={(e) => set("default_lng", e.target.value)} />
              </Field>
              <Field label="默认纬度">
                <Input value={form.default_lat || ""} onChange={(e) => set("default_lat", e.target.value)} />
              </Field>
              <Field label="坐标随机偏移（米）" hint="0 表示完全复用历史坐标">
                <Input
                  type="number"
                  min={0}
                  max={200}
                  value={form.coord_jitter_m || "0"}
                  onChange={(e) => set("coord_jitter_m", e.target.value)}
                />
              </Field>
              <Field label="定时随机延迟（秒）">
                <Input
                  type="number"
                  min={0}
                  max={3600}
                  value={form.jitter_max || "0"}
                  onChange={(e) => set("jitter_max", e.target.value)}
                />
              </Field>
              <ToggleRow
                label="沿用上次照片"
                checked={enabled("use_last_photo")}
                onChange={(v) => set("use_last_photo", v ? "1" : "0")}
              />
              <ToggleRow
                label="沿用历史坐标"
                checked={enabled("use_last_coords")}
                onChange={(v) => set("use_last_coords", v ? "1" : "0")}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">照片</CardTitle>
              <CardDescription>每个账号使用独立目录，找不到时按历史记录回溯。</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Field label="照片根目录">
                <Input value={form.photo_root || ""} onChange={(e) => set("photo_root", e.target.value)} />
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="选择方式">
                  <Select value={form.photo_mode || "random"} onValueChange={(v) => set("photo_mode", v)}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="random">随机</SelectItem>
                      <SelectItem value="rotate">每天轮换</SelectItem>
                      <SelectItem value="fixed">固定一张</SelectItem>
                    </SelectContent>
                  </Select>
                </Field>
                <Field label="固定文件名">
                  <Input value={form.photo_fixed || ""} onChange={(e) => set("photo_fixed", e.target.value)} />
                </Field>
              </div>
              <div className="rounded-lg border bg-muted/30 p-3">
                <div className="mb-2 text-xs text-muted-foreground">
                  {photosQuery.data?.dir || "账号目录"}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {photosQuery.data?.auto ? (
                    <span className="rounded-full bg-secondary px-2 py-1 text-xs">
                      {photosQuery.data.auto.name}
                      {photosQuery.data.auto.meta?.source_date ? `（${photosQuery.data.auto.meta.source_date}）` : ""}
                    </span>
                  ) : null}
                  {(photosQuery.data?.photos || []).map((name) => (
                    <span key={name} className="rounded-full bg-secondary px-2 py-1 text-xs">
                      {name}
                    </span>
                  ))}
                  {!photosQuery.data?.auto && !photosQuery.data?.photos?.length ? (
                    <span className="text-xs text-muted-foreground">账号相册为空</span>
                  ) : null}
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <input
                  ref={fileRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.bmp"
                  className="hidden"
                  onChange={(e) => void uploadPhoto(e.target.files?.[0])}
                />
                <Button variant="outline" onClick={() => fileRef.current?.click()}>
                  <ImagePlus className="h-4 w-4" />
                  上传照片
                </Button>
                <Button variant="ghost" onClick={() => void autoPhoto()}>
                  <Wand2 className="h-4 w-4" />
                  自动沿用历史
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="notify">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">PushPlus 通知</CardTitle>
              <CardDescription>签到成功、失败或会话失效时推送到微信。</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Field label="PushPlus Token" hint="已配置时留空表示不修改">
                <Input
                  type="password"
                  value={form.pushplus_token || ""}
                  onChange={(e) => set("pushplus_token", e.target.value)}
                  placeholder={settingsQuery.data?.pushplus_configured ? "已配置，留空不修改" : "填写 token"}
                />
              </Field>
              <div className="grid gap-3 sm:grid-cols-2">
                <ToggleRow label="启用 PushPlus" checked={enabled("pushplus_enabled")} onChange={(v) => set("pushplus_enabled", v ? "1" : "0")} />
                <ToggleRow label="签到成功通知" checked={enabled("notify_success")} onChange={(v) => set("notify_success", v ? "1" : "0")} />
                <ToggleRow label="签到失败通知" checked={enabled("notify_fail")} onChange={(v) => set("notify_fail", v ? "1" : "0")} />
                <ToggleRow label="会话失效通知" checked={enabled("notify_expire")} onChange={(v) => set("notify_expire", v ? "1" : "0")} />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={() => testMutation.mutate()} disabled={testMutation.isPending}>
                  <Send className="h-4 w-4" />
                  测试通知
                </Button>
                <Button
                  variant="outline"
                  onClick={() => schedulerTestMutation.mutate()}
                  disabled={schedulerTestMutation.isPending}
                >
                  <Timer className="h-4 w-4" />
                  定时任务测试
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="advanced">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">调度</CardTitle>
              <CardDescription>默认 22:00 预热，22:30 开始签到，23:40 截止。</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <Field label="预热时间">
                <Input type="time" value={form.warmup_time || "22:00"} onChange={(e) => set("warmup_time", e.target.value)} />
              </Field>
              <Field label="开始签到">
                <Input type="time" value={form.sign_time || "22:30"} onChange={(e) => set("sign_time", e.target.value)} />
              </Field>
              <Field label="重试截止">
                <Input type="time" value={form.retry_until || "23:40"} onChange={(e) => set("retry_until", e.target.value)} />
              </Field>
              <Field label="重试间隔（分钟）">
                <Input type="number" min={1} max={60} value={form.retry_interval || "10"} onChange={(e) => set("retry_interval", e.target.value)} />
              </Field>
              <Field label="门禁复核等待（秒）">
                <Input type="number" min={0} max={600} value={form.gate_recheck_seconds || "120"} onChange={(e) => set("gate_recheck_seconds", e.target.value)} />
              </Field>
              <ToggleRow
                label="启用定时任务"
                checked={enabled("schedule_enabled")}
                onChange={(v) => set("schedule_enabled", v ? "1" : "0")}
              />
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      {children}
      {hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
    </div>
  )
}

function ToggleRow({
  label,
  checked,
  onChange,
}: {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
}) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-lg border px-3 py-2.5">
      <span className="text-sm">{label}</span>
      <Switch checked={checked} onCheckedChange={onChange} />
    </div>
  )
}
