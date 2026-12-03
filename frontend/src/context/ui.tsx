import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react'

export interface Toast {
  id: number
  kind: 'success' | 'error' | 'info'
  message: string
  action?: { label: string; onClick: () => void }
}

interface UIState {
  assistantOpen: boolean
  setAssistantOpen: (open: boolean) => void
  cartOpen: boolean
  setCartOpen: (open: boolean) => void
  toasts: Toast[]
  toast: (t: Omit<Toast, 'id'>) => void
  dismissToast: (id: number) => void
}

const UIContext = createContext<UIState | null>(null)

export function UIProvider({ children }: { children: ReactNode }) {
  const [assistantOpen, setAssistantOpen] = useState(false)
  const [cartOpen, setCartOpen] = useState(false)
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(1)

  const dismissToast = useCallback((id: number) => setToasts((ts) => ts.filter((t) => t.id !== id)), [])
  const toast = useCallback(
    (t: Omit<Toast, 'id'>) => {
      const id = nextId.current++
      setToasts((ts) => [...ts.slice(-2), { ...t, id }])
      setTimeout(() => dismissToast(id), t.kind === 'error' ? 6000 : 3500)
    },
    [dismissToast],
  )

  const value = useMemo(
    () => ({ assistantOpen, setAssistantOpen, cartOpen, setCartOpen, toasts, toast, dismissToast }),
    [assistantOpen, cartOpen, toasts, toast, dismissToast],
  )
  return <UIContext.Provider value={value}>{children}</UIContext.Provider>
}

export function useUI() {
  const ctx = useContext(UIContext)
  if (!ctx) throw new Error('useUI fuera de UIProvider')
  return ctx
}
