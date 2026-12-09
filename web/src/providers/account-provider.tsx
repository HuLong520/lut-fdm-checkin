import { useQuery } from "@tanstack/react-query"
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react"
import { api } from "@/lib/api"
import type { Account } from "@/lib/types"

interface AccountContextValue {
  accounts: Account[]
  account?: Account
  currentKey: string
  setCurrentKey: (key: string) => void
  isLoading: boolean
  error?: Error | null
  refresh: () => void
}

const AccountContext = createContext<AccountContextValue | null>(null)
const STORAGE_KEY = "fdm.currentAccount"

export function AccountProvider({ children }: { children: ReactNode }) {
  const [currentKey, setCurrentKeyState] = useState(() => localStorage.getItem(STORAGE_KEY) || "")
  const query = useQuery({
    queryKey: ["accounts"],
    queryFn: () => api.get<{ accounts: Account[] }>("/api/accounts").then((r) => r.accounts),
  })
  const accounts = query.data ?? []

  const current = useMemo(() => {
    return accounts.find((a) => a.phone === currentKey) ?? accounts[0]
  }, [accounts, currentKey])

  useEffect(() => {
    if (current && current.phone !== currentKey) {
      setCurrentKeyState(current.phone)
      localStorage.setItem(STORAGE_KEY, current.phone)
    }
    if (!accounts.length && currentKey) {
      setCurrentKeyState("")
      localStorage.removeItem(STORAGE_KEY)
    }
  }, [accounts.length, current, currentKey])

  const setCurrentKey = (key: string) => {
    setCurrentKeyState(key)
    localStorage.setItem(STORAGE_KEY, key)
  }

  return (
    <AccountContext.Provider
      value={{
        accounts,
        account: current,
        currentKey: current?.phone ?? "",
        setCurrentKey,
        isLoading: query.isLoading,
        error: query.error as Error | null,
        refresh: () => void query.refetch(),
      }}
    >
      {children}
    </AccountContext.Provider>
  )
}

export function useAccount() {
  const value = useContext(AccountContext)
  if (!value) throw new Error("useAccount must be used inside AccountProvider")
  return value
}
