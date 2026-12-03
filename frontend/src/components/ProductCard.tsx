import { Check, Scale, ShoppingCart } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useCompare } from '../context/compare'
import { useCart } from '../hooks/useCart'
import type { ProductSummary } from '../lib/types'
import { ProductImage } from './ProductImage'
import { Price, Rating, StockBadge } from './ui'

export function ProductCard({ p }: { p: ProductSummary }) {
  const { add } = useCart()
  const compare = useCompare()
  const unavailable = p.available_qty === 0
  const selected = compare.has(p.product_id)

  return (
    <article className="group relative flex flex-col overflow-hidden rounded-2xl bg-white ring-1 ring-zinc-200/80 transition hover:-translate-y-0.5 hover:shadow-xl hover:shadow-zinc-200/60 hover:ring-zinc-300">
      <Link to={`/producto/${p.product_id}`} className="block">
        <ProductImage category={p.category} brand={p.brand} className="aspect-[4/3]" dimmed={unavailable} />
      </Link>
      {p.discount_percent > 0 && !unavailable && (
        <span className="absolute left-3 top-3 rounded-lg bg-ink px-2 py-1 text-[11px] font-bold text-white">
          {Math.round(p.discount_percent)}% OFF
        </span>
      )}
      <button
        onClick={() => compare.toggle(p)}
        title={selected ? 'Quitar de la comparación' : 'Agregar a la comparación'}
        className={`absolute right-3 top-3 flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold backdrop-blur transition ${
          selected ? 'bg-brand-600 text-white' : 'bg-white/80 text-zinc-600 opacity-0 hover:bg-white group-hover:opacity-100'
        }`}
      >
        {selected ? <Check size={12} /> : <Scale size={12} />}
        {selected ? 'Comparando' : 'Comparar'}
      </button>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="truncate text-xs font-medium text-zinc-500">{p.brand} · {p.subcategory}</span>
          <Rating value={p.rating} />
        </div>
        <Link to={`/producto/${p.product_id}`} className="line-clamp-2 font-semibold leading-snug hover:text-brand-700">
          {p.name}
        </Link>
        <p className="line-clamp-2 text-xs text-zinc-500">{p.short_description}</p>
        <div className="mt-auto space-y-3 pt-2">
          <div className="flex items-end justify-between gap-2">
            <Price p={p} />
            <StockBadge status={p.stock_status} qty={p.available_qty} />
          </div>
          <button
            disabled={unavailable || add.isPending}
            onClick={() => add.mutate({ productId: p.product_id, name: p.name })}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-zinc-900 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-600 disabled:bg-zinc-200 disabled:text-zinc-500"
          >
            <ShoppingCart size={16} />
            {unavailable ? 'Sin stock' : 'Agregar al carrito'}
          </button>
        </div>
      </div>
    </article>
  )
}
