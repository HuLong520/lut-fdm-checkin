export interface Account {
  phone: string
  username: string
  label: string
  enabled: number
  last_check?: number
  last_error?: string
  lng?: number | null
  lat?: number | null
  updated_at?: number
  castgc_present: boolean
  castgc_expires?: number | null
}

export interface Task {
  signInstanceWid: string
  signWid: string
  taskName: string
  senderUserName?: string
  singleTaskBeginTime: string
  singleTaskEndTime: string
  _status: string
  _display_status?: string
  _can_sign: boolean
  _gate?: "gate" | "pending_gate" | "none" | string
  _phone_start?: string
  _phone_end?: string
}

export interface SignRecord {
  signDate: string
  taskName: string
  status?: string
  late?: number | null
  isMalposition?: string | null
  signInstanceWid?: string
  signWid?: string
}

export type RecordDetail = Record<string, unknown>

export interface MonthStats {
  totalSignNum?: number
  signNum?: number
  unSignNum?: number
  leaveNum?: number
  signedData?: SignRecord[]
  unSignedData?: SignRecord[]
  leaveData?: SignRecord[]
  stuInfo?: { stuName?: string; stuId?: string }
}

export interface LastSign {
  task_name?: string
  sign_time?: string
  sign_date?: string
  lng?: number | null
  lat?: number | null
  address?: string
  source?: string
  has_photo?: boolean
  photo_name?: string
}

export interface LogEntry {
  ts: number
  time: string
  level: string
  phone?: string
  message: string
}

export interface PhotoInfo {
  dir: string
  photos: string[]
  auto?: { name: string; meta?: { source_date?: string } } | null
}

export type SettingValue = string | number | boolean | null | undefined
export type Settings = Record<string, SettingValue>
