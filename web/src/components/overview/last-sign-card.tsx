import { MapPin, ImageIcon } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import type { LastSign } from "@/lib/types"

export function LastSignCard({ last, loading }: { last?: LastSign | null; loading: boolean }) {
  return (
    <Card className="self-start xl:col-span-4">
      <CardHeader>
        <CardTitle className="text-base">上次签到</CardTitle>
        <CardDescription>坐标和照片的默认来源</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {loading ? (
          <div className="space-y-2">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-4 w-56" />
            <Skeleton className="h-4 w-32" />
          </div>
        ) : last ? (
          <>
            <div className="font-medium">{last.task_name || "查寝"}</div>
            <div className="flex items-center gap-2 text-muted-foreground">
              <MapPin className="h-3.5 w-3.5" />
              <span className="truncate">{last.address || "无地址记录"}</span>
            </div>
            <div className="text-xs text-muted-foreground">
              {last.sign_time || "—"}
              {last.lng && last.lat ? ` · ${last.lng}, ${last.lat}` : ""}
            </div>
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <ImageIcon className="h-3.5 w-3.5" />
              {last.has_photo ? last.photo_name || "有照片" : "无照片"}
            </div>
          </>
        ) : (
          <p className="text-muted-foreground">还没有手动签到记录，将使用历史坐标和照片。</p>
        )}
      </CardContent>
    </Card>
  )
}
