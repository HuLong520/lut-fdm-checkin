import { useQuery } from "@tanstack/react-query"
import { api } from "@/lib/api"
import type { LastSign, LogEntry, MonthStats, PhotoInfo, RecordDetail, Settings, Task } from "@/lib/types"

export function useTasks(phone?: string) {
  return useQuery({
    queryKey: ["tasks", phone],
    queryFn: () =>
      api
        .get<{ tasks: Task[]; serverTime: string }>(`/api/tasks?phone=${encodeURIComponent(phone!)}`)
        .then((r) => r.tasks),
    enabled: Boolean(phone),
  })
}

export function useSettings() {
  return useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<{ settings: Settings }>("/api/settings").then((r) => r.settings),
  })
}

export function useLastSign(phone?: string) {
  return useQuery({
    queryKey: ["last-sign", phone],
    queryFn: () =>
      api
        .get<{ last: LastSign | null }>(`/api/last_sign?phone=${encodeURIComponent(phone!)}`)
        .then((r) => r.last),
    enabled: Boolean(phone),
  })
}

export function useLogs() {
  return useQuery({
    queryKey: ["logs"],
    queryFn: () => api.get<{ logs: LogEntry[] }>("/api/logs").then((r) => r.logs),
    refetchInterval: 15_000,
  })
}

export function useHistory(phone?: string, month?: string) {
  return useQuery({
    queryKey: ["history", phone, month],
    queryFn: () =>
      api.get<{ stats: MonthStats; days: unknown[] }>(
        `/api/history?phone=${encodeURIComponent(phone!)}&month=${encodeURIComponent(month!)}`,
      ),
    enabled: Boolean(phone && month),
  })
}

export function usePhotos(phone?: string) {
  return useQuery({
    queryKey: ["photos", phone],
    queryFn: () =>
      api.get<PhotoInfo>(`/api/photos?phone=${encodeURIComponent(phone!)}`),
    enabled: Boolean(phone),
  })
}

export function useRecordDetail(
  phone?: string,
  record?: { signInstanceWid?: string; signWid?: string } | null,
) {
  return useQuery({
    queryKey: ["record-detail", phone, record?.signInstanceWid, record?.signWid],
    queryFn: () =>
      api
        .get<{ detail: RecordDetail }>(
          `/api/history/detail?phone=${encodeURIComponent(phone!)}` +
            `&signInstanceWid=${encodeURIComponent(record?.signInstanceWid || "")}` +
            `&signWid=${encodeURIComponent(record?.signWid || "")}`,
        )
        .then((r) => r.detail),
    enabled: Boolean(phone && record?.signInstanceWid && record?.signWid),
  })
}
