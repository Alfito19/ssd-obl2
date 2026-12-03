import { useQuery } from '@tanstack/react-query'
import { Check, ChevronDown, ChevronRight, MapPin, RotateCcw, ShieldCheck, Sparkles, ThumbsDown, Truck } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ProductCard } from '../components/ProductCard'
import { ProductImage } from '../components/ProductImage'
import { Button, EmptyState, Price, QuantityStepper, Rating, Skeleton, StockBadge } from '../components/ui'
import { useChat } from '../context/chat'
import { useCart } from '../hooks/useCart'
import { api, ApiError } from '../lib/api'
import { categoryEs, RELATION_LABEL, useEs } from '../lib/format'
import type { RelationType } from '../lib/types'

export function ProductPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const { ask } = useChat()
  const { add } = useCart()
  const [qty, setQty] = useState(1)
  const [storesOpen, setStoresOpen] = useState(false)
  const product = useQuery({ queryKey: ['product', id], queryFn: () => api.product(id), retry: false })

  if (product.isLoading)
    return (
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-10 lg:grid-cols-2">
        <Skeleton className="aspect-square" />
        <div className="space-y-4">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-6 w-1/3" />
          <Skeleton className="h-40" />
        </div>
      </div>
    )

  if (product.isError || !product.data)
    return (
      <EmptyState icon={<Sparkles size={28} />} title="Producto no encontrado">
        {product.error instanceof ApiError ? product.error.message : 'No pudimos cargar el producto.'}
        <div className="mt-4">
          <Link to="/productos" className="font-semibold text-brand-600">
            Ver el catálogo
          </Link>
        </div>
      </EmptyState>
    )

  const p = product.data
  const unavailable = p.available_qty === 0
  const specGroups = Object.entries(
    p.specifications.reduce<Record<string, typeof p.specifications>>((acc, s) => {
      ;(acc[s.group] ??= []).push(s)
      return acc
    }, {}),
  )
  const relatedByType = (type: RelationType) => p.related.filter((r) => r.relation_type === type).map((r) => r.product)

  const addToCart = async (thenCheckout: boolean) => {
    await add.mutateAsync({ productId: p.product_id, quantity: qty, name: p.name })
    if (thenCheckout) navigate('/checkout')
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <nav className="mb-6 flex items-center gap-1.5 text-sm text-zinc-500">
        <Link to="/productos" className="hover:text-ink">Productos</Link>
        <ChevronRight size={14} />
        <Link to={`/productos?category=${encodeURIComponent(p.category)}`} className="hover:text-ink">
          {categoryEs(p.category)}
        </Link>
        <ChevronRight size={14} />
        <span className="truncate text-zinc-700">{p.name}</span>
      </nav>

      <div className="grid gap-10 lg:grid-cols-2">
        <ProductImage category={p.category} brand={p.brand} className="aspect-square rounded-3xl lg:sticky lg:top-32" iconSize={160} dimmed={!p.active} />

        <div>
          <div className="flex items-center gap-3 text-sm">
            <span className="font-semibold text-brand-700">{p.brand}</span>
            <span className="text-zinc-300">•</span>
            <span className="text-zinc-500">{p.subcategory}</span>
            <span className="text-zinc-300">•</span>
            <span className="text-zinc-400">SKU {p.sku}</span>
          </div>
          <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">{p.name}</h1>
          <div className="mt-3">
            <Rating value={p.rating} count={p.review_count} />
          </div>
          <p className="mt-4 text-zinc-600">{p.short_description}</p>

          <div className="mt-6 rounded-2xl bg-white p-5 ring-1 ring-zinc-200">
            <Price p={p} size="lg" />
            <p className="mt-1 text-xs text-zinc-500">Precio final con impuestos incluidos</p>

            <div className="mt-4 flex items-center gap-3">
              <StockBadge status={p.stock_status} qty={p.available_qty} />
              {p.active && p.available_qty > 0 && (
                <button onClick={() => setStoresOpen((v) => !v)} className="flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-ink">
                  <MapPin size={13} /> Ver stock por local <ChevronDown size={13} className={storesOpen ? 'rotate-180' : ''} />
                </button>
              )}
            </div>
            {storesOpen && (
              <ul className="mt-3 grid grid-cols-2 gap-2 text-xs">
                {p.stock_by_warehouse.map((w) => (
                  <li key={w.warehouse_id} className="flex justify-between rounded-lg bg-zinc-50 px-3 py-2">
                    <span>{w.name}</span>
                    <span className={w.available_qty ? 'font-semibold text-emerald-700' : 'text-zinc-400'}>
                      {w.available_qty ? `${w.available_qty} u.` : 'Sin stock'}
                    </span>
                  </li>
                ))}
              </ul>
            )}

            {p.active ? (
              <div className="mt-5 flex flex-wrap items-center gap-3">
                <QuantityStepper value={qty} max={Math.max(p.available_qty, 1)} onChange={setQty} disabled={unavailable} />
                <Button className="flex-1 py-3" disabled={unavailable} loading={add.isPending} onClick={() => void addToCart(false).catch(() => {})}>
                  {unavailable ? 'Sin stock' : 'Agregar al carrito'}
                </Button>
                <Button variant="dark" className="flex-1 py-3" disabled={unavailable} onClick={() => void addToCart(true).catch(() => {})}>
                  Comprar ahora
                </Button>
              </div>
            ) : (
              <p className="mt-4 rounded-xl bg-zinc-100 p-3 text-sm text-zinc-600">Este producto ya no está a la venta.</p>
            )}
            {unavailable && p.active && (
              <button
                onClick={() => ask(`El ${p.name} no tiene stock. ¿Qué alternativa similar me recomendás?`)}
                className="mt-3 flex items-center gap-2 text-sm font-semibold text-brand-600 hover:text-brand-800"
              >
                <Sparkles size={15} /> Pedile a Nova una alternativa con stock
              </button>
            )}
          </div>

          <div className="mt-4 grid grid-cols-3 gap-2 text-xs text-zinc-600">
            <Perk icon={<Truck size={16} />} text="Envío gratis desde USD 150" />
            <Perk icon={<ShieldCheck size={16} />} text={p.warranty_months ? `${p.warranty_months} meses de garantía` : 'Garantía oficial'} />
            <Perk icon={<RotateCcw size={16} />} text={p.return_days ? `${p.return_days} días para devolver` : 'Devolución'} />
          </div>

          <button
            onClick={() => ask(`Contame más sobre el ${p.name}. ¿Para qué tipo de uso me conviene y qué alternativas hay?`)}
            className="mt-4 flex w-full items-center gap-3 rounded-2xl bg-linear-to-r from-brand-50 to-mint-500/10 p-4 text-left ring-1 ring-brand-100 transition hover:ring-brand-300"
          >
            <Sparkles className="shrink-0 text-brand-600" />
            <span className="flex-1 text-sm">
              <b>¿Tenés dudas?</b> Preguntale a Nova si este producto te sirve para lo que necesitás.
            </span>
            <ChevronRight size={18} className="text-brand-400" />
          </button>

          {(p.recommended_for.length > 0 || p.not_recommended_for.length > 0) && (
            <div className="mt-8 grid gap-4 sm:grid-cols-2">
              {p.recommended_for.length > 0 && (
                <div>
                  <h3 className="mb-2 text-sm font-bold">Ideal para</h3>
                  <ul className="space-y-1.5 text-sm text-zinc-600">
                    {p.recommended_for.map((r) => (
                      <li key={r} className="flex items-center gap-2"><Check size={15} className="text-emerald-600" /> {useEs(r)}</li>
                    ))}
                  </ul>
                </div>
              )}
              {p.not_recommended_for.length > 0 && (
                <div>
                  <h3 className="mb-2 text-sm font-bold">No recomendado para</h3>
                  <ul className="space-y-1.5 text-sm text-zinc-600">
                    {p.not_recommended_for.map((r) => (
                      <li key={r} className="flex items-center gap-2"><ThumbsDown size={14} className="text-zinc-400" /> {useEs(r)}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <div className="mt-8">
            <h3 className="mb-2 text-sm font-bold">Descripción</h3>
            <p className="text-sm leading-relaxed text-zinc-600">{p.description}</p>
            {p.key_features.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {p.key_features.map((f) => (
                  <span key={f} className="rounded-lg bg-zinc-100 px-2.5 py-1 text-xs font-medium text-zinc-700">{f}</span>
                ))}
              </div>
            )}
          </div>

          <div className="mt-8">
            <h3 className="mb-3 text-sm font-bold">Especificaciones</h3>
            <div className="overflow-hidden rounded-2xl ring-1 ring-zinc-200">
              {specGroups.map(([group, specs]) => (
                <div key={group}>
                  <div className="bg-zinc-50 px-4 py-2 text-xs font-bold uppercase tracking-wider text-zinc-500">{group}</div>
                  {specs.map((s) => (
                    <div key={s.name} className="flex justify-between border-t border-zinc-100 bg-white px-4 py-2.5 text-sm">
                      <span className="text-zinc-500">{s.name}</span>
                      <span className="font-medium">{s.value}</span>
                    </div>
                  ))}
                </div>
              ))}
              <div className="flex justify-between border-t border-zinc-100 bg-white px-4 py-2.5 text-sm">
                <span className="text-zinc-500">Color</span>
                <span className="font-medium">{p.color ?? '—'}</span>
              </div>
              {p.dimensions_cm && (
                <div className="flex justify-between border-t border-zinc-100 bg-white px-4 py-2.5 text-sm">
                  <span className="text-zinc-500">Medidas / peso</span>
                  <span className="font-medium">{p.dimensions_cm} cm · {p.weight_kg} kg</span>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {(['alternative_to', 'accessory_for', 'often_bought_with'] as const).map((type) => {
        const items = relatedByType(type)
        if (!items.length) return null
        return (
          <section key={type} className="mt-14">
            <h2 className="mb-5 text-2xl font-bold tracking-tight">{RELATION_LABEL[type]}</h2>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-4">
              {items.slice(0, 4).map((r) => (
                <ProductCard key={r.product_id} p={r} />
              ))}
            </div>
          </section>
        )
      })}
    </div>
  )
}

function Perk({ icon, text }: { icon: React.ReactNode; text: string }) {
  return (
    <div className="flex flex-col items-center gap-1.5 rounded-xl bg-white p-3 text-center ring-1 ring-zinc-200">
      <span className="text-brand-600">{icon}</span>
      {text}
    </div>
  )
}
