import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import type { ProductSummary } from '../lib/types'
import { useUI } from './ui'

const MAX = 4

interface CompareState {
  items: ProductSummary[]
  has: (id: string) => boolean
  toggle: (p: ProductSummary) => void
  clear: () => void
}

const CompareContext = createContext<CompareState | null>(null)

/** Bandeja de comparación: el usuario marca hasta 4 productos desde el catálogo. */
export function CompareProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ProductSummary[]>([])
  const { toast } = useUI()

  const has = useCallback((id: string) => items.some((p) => p.product_id === id), [items])
  const toggle = useCallback(
    (p: ProductSummary) =>
      setItems((cur) => {
        if (cur.some((x) => x.product_id === p.product_id)) return cur.filter((x) => x.product_id !== p.product_id)
        if (cur.length >= MAX) {
          toast({ kind: 'info', message: `Podés comparar hasta ${MAX} productos a la vez.` })
          return cur
        }
        return [...cur, p]
      }),
    [toast],
  )
  const clear = useCallback(() => setItems([]), [])
  const value = useMemo(() => ({ items, has, toggle, clear }), [items, has, toggle, clear])
  return <CompareContext.Provider value={value}>{children}</CompareContext.Provider>
}

export function useCompare() {
  const ctx = useContext(CompareContext)
  if (!ctx) throw new Error('useCompare fuera de CompareProvider')
  return ctx
}
