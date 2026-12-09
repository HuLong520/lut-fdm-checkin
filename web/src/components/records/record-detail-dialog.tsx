import { ExternalLink, ImageIcon, MapPin, Smartphone } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import { useRecordDetail } from "@/hooks/use-data"
import type { SignRecord } from "@/lib/types"

const SIGN_MODE: Record<string, string> = {
  "0": "定位 / 拍照",
  "1": "扫码",
  "2": "扫码",
  "3": "门禁 / IoT",
  "4": "扫码",
  "5": "NFC",
}

const SIGN_STATUS: Record<string, string> = {
  "0": "未签",
  "4": "已签",
  "5": "请假",
}

export function RecordDetailDialog({
  open,
  onOpenChange,
  phone,
  record,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  phone?: string
  record?: (SignRecord & { status?: string }) | null
}) {
  const query = useRecordDetail(phone, record)
  const detail = query.data
  const photoUrl = String(detail?.signPhotoUrl || "")
  const device = (detail?.deviceInfoExtVo || null) as Record<string, unknown> | null
  const photograph = (detail?.photograph || []) as Array<{ content?: string }>
  const signed = record?.status === "已签" || String(detail?.signStatus) === "4"

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <div className="flex items-start justify-between gap-4 pr-6">
            <div className="space-y-1">
              <DialogTitle>{String(detail?.taskName || record?.taskName || "签到详情")}</DialogTitle>
              <DialogDescription>
                {record?.signDate || "—"} · {String(detail?.senderUserName || "发起人未知")}
              </DialogDescription>
            </div>
            <Badge variant={signed ? "success" : "warning"}>{signed ? "已签" : "未签"}</Badge>
          </div>
        </DialogHeader>

        <ScrollArea className="max-h-[68vh] pr-3">
          {query.isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 7 }).map((_, index) => (
                <Skeleton key={index} className="h-10 w-full" />
              ))}
            </div>
          ) : query.isError ? (
            <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
              {query.error instanceof Error ? query.error.message : "详情加载失败"}
            </div>
          ) : (
            <div className="space-y-5">
              <div className="grid gap-3 sm:grid-cols-2">
                <Info label="签到时间" value={String(detail?.signTime || "—")} />
                <Info
                  label="签到方式"
                  value={SIGN_MODE[String(detail?.signMode ?? "")] || String(detail?.signMode ?? "—")}
                />
                <Info label="任务时段" value={`${String(detail?.singleTaskBeginTime || "—")} → ${String(detail?.singleTaskEndTime || "—")}`} />
                <Info label="手机签到截止" value={String(detail?.mobileEndTime || "—")} />
                <Info label="迟到" value={String(detail?.late ?? detail?.isLate ?? 0)} />
                <Info label="异常位置" value={String(detail?.isMalposition ?? 0)} />
                <Info label="拍照要求" value={String(detail?.isPhoto ?? 0) === "1" ? "需要" : "不需要"} />
                <Info
                  label="签到状态"
                  value={
                    SIGN_STATUS[String(detail?.signStatus ?? "")] ||
                    String(detail?.signStatus ?? "—")
                  }
                />
              </div>

              <div className="rounded-lg border bg-muted/30 p-3">
                <div className="mb-2 flex items-center gap-2 text-xs font-medium text-muted-foreground">
                  <MapPin className="h-3.5 w-3.5" />
                  位置
                </div>
                <div className="text-sm">{String(detail?.signAddress || "无地址记录")}</div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {detail?.longitude != null && detail?.latitude != null
                    ? `${detail.longitude}, ${detail.latitude}`
                    : "门禁/无坐标记录"}
                </div>
              </div>

              {device ? (
                <div className="rounded-lg border bg-muted/30 p-3">
                  <div className="mb-2 flex items-center gap-2 text-xs font-medium text-muted-foreground">
                    <Smartphone className="h-3.5 w-3.5" />
                    门禁设备
                  </div>
                  <div className="text-sm">
                    {String(device.deviceFactoryName || "未知设备")}
                    {device.deviceName ? ` / ${String(device.deviceName)}` : ""}
                  </div>
                </div>
              ) : null}

              {photograph.length ? (
                <div>
                  <div className="mb-2 text-xs font-medium text-muted-foreground">拍照要求</div>
                  <div className="flex flex-wrap gap-1.5">
                    {photograph.map((item, index) => (
                      <span key={index} className="rounded-full bg-secondary px-2 py-1 text-xs">
                        {item.content || "拍照"}
                      </span>
                    ))}
                  </div>
                </div>
              ) : null}

              {photoUrl ? (
                <div>
                  <div className="mb-2 flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
                      <ImageIcon className="h-3.5 w-3.5" />
                      签到照片
                    </div>
                    <a
                      href={photoUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                    >
                      打开原图
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                  <img
                    src={photoUrl}
                    alt="签到照片"
                    className="max-h-80 w-full rounded-lg border bg-muted object-contain"
                  />
                </div>
              ) : null}

              <Separator />
              <details className="group">
                <summary className="cursor-pointer text-xs font-medium text-muted-foreground">
                  全部原始字段
                </summary>
                <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-zinc-950 p-3 font-mono text-[11px] leading-relaxed text-zinc-300">
                  {JSON.stringify(detail, null, 2)}
                </pre>
              </details>
            </div>
          )}
        </ScrollArea>
      </DialogContent>
    </Dialog>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border bg-card px-3 py-2.5">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1 truncate text-sm font-medium">{value}</div>
    </div>
  )
}
