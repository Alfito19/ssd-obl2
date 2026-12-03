import { LoaderCircle, Minus, Plus, Star } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { money, STOCK_LABEL } from '../lib/format'
import type { ProductSummary } from '../lib/types'

// ---------------------------------------------------------------- Button

type Variant = 'primary' | 'secondary' | 'ghost' | 'dark'
const VARIANTS: Record<Variant, string> = {
  primary: 'bg-brand-600 text-white hover:bg-brand-700 shadow-sm shadow-brand-600/25',
  secondary: 'bg-white text-ink ring-1 ring-zinc-200 hover:bg-zinc-50 hover:ring-zinc-300',
  ghost: 'text-zinc-600 hover:bg-zinc-100 hover:text-ink',
  dark: 'bg-ink text-white hover:bg-zinc-800',
}

export function Button({
  variant = 'primary',
  loading,
  className = '',
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  return (
    <button
      {...props}
      disabled={props.disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
    >
      {loading && <LoaderCircle size={16} className="animate-spin" />}
      {children}
    </button>
  )
}

// ----------------------------------------------------------------- Price

export function Price({ p, size = 'md' }: { p: Pick<ProductSummary, 'price' | 'list_price' | 'discount_percent'>; size?: 'sm' | 'md' | 'lg' }) {
  const main = { sm: 'text-sm', md: 'text-lg', lg: 'text-3xl' }[size]
  return (
    <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
      <span className={`${main} font-bold tracking-tight text-ink`}>{money(p.price)}</span>
      {p.discount_percent > 0 && (
        <>
          <span className="text-xs text-zinc-400 line-through">{money(p.list_price)}</span>
          <span className="rounded-md bg-mint-500/15 px-1.5 py-0.5 text-[11px] font-bold text-emerald-700">
            -{Math.round(p.discount_percent)}%
          </span>
        </>
      )}
    </div>
  )
}

// ----------------------------------------------------------------- Stock

const STOCK_STYLE: Record<string, string> = {
  'In stock': 'bg-emerald-50 text-emerald-700 ring-emerald-600/15',
  'Low stock': 'bg-amber-50 text-amber-700 ring-amber-600/20',
  'Out of stock': 'bg-zinc-100 text-zinc-500 ring-zinc-500/15',
  Discontinued: 'bg-zinc-100 text-zinc-500 ring-zinc-500/15',
}

export function StockBadge({ status, qty }: { status: string; qty?: number }) {
  const label =
    status === 'Low stock' && qty !== undefined ? `Últimas ${qty} unidades` : (STOCK_LABEL[status] ?? status)
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ${STOCK_STYLE[status] ?? ''}`}>
      <span className="size-1.5 rounded-full bg-current" />
      {label}
    </span>
  )
}

// ---------------------------------------------------------------- Rating

export function Rating({ value, count }: { value: number | null; count?: number | null }) {
  if (value == null) return null
  return (
    <span className="inline-flex items-center gap-1 text-xs text-zinc-500">
      <Star size={13} className="fill-amber-400 text-amber-400" />
      <span className="font-semibold text-zinc-700">{value.toFixed(1)}</span>
      {count != null && <span>({count.toLocaleString('es-UY')})</span>}
    </span>
  )
}

// ------------------------------------------------------------- Quantity

export function QuantityStepper({
  value,
  max,
  onChange,
  disabled,
  small,
}: {
  value: number
  max: number
  onChange: (n: number) => void
  disabled?: boolean
  small?: boolean
}) {
  const btn = `flex items-center justify-center text-zinc-600 transition hover:bg-zinc-100 disabled:opacity-30 ${small ? 'size-7' : 'size-9'}`
  return (
    <div className="inline-flex items-center overflow-hidden rounded-xl ring-1 ring-zinc-200">
      <button type="button" className={btn} disabled={disabled || value <= 1} onClick={() => onChange(value - 1)} aria-label="Menos">
        <Minus size={14} />
      </button>
      <span className={`min-w-8 text-center font-semibold tabular-nums ${small ? 'text-sm' : ''}`}>{value}</span>
      <button type="button" className={btn} disabled={disabled || value >= max} onClick={() => onChange(value + 1)} aria-label="Más">
        <Plus size={14} />
      </button>
    </div>
  )
}

// ------------------------------------------------------------- Varios

export function Spinner({ className = '' }: { className?: string }) {
  return <LoaderCircle className={`animate-spin text-brand-500 ${className}`} />
}

export function EmptyState({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-16 text-center">
      <div className="mb-4 flex size-16 items-center justify-center rounded-2xl bg-brand-50 text-brand-500">{icon}</div>
      <h3 className="text-lg font-semibold">{title}</h3>
      {children && <div className="mt-1 max-w-sm text-sm text-zinc-500">{children}</div>}
    </div>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-zinc-200/70 ${className}`} />
}
