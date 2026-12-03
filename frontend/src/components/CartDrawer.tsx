import { AlertTriangle, ShoppingBag, Trash2, Truck, X } from 'lucide-react'
import { useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useUI } from '../context/ui'
import { useCart } from '../hooks/useCart'
import { money, pluralize } from '../lib/format'
import { ProductImage } from './ProductImage'
import { Button, EmptyState, QuantityStepper } from './ui'

export const FREE_SHIPPING_FROM = 150

export function FreeShippingBar({ subtotal }: { subtotal: number }) {
  const missing = FREE_SHIPPING_FROM - subtotal
  const pct = Math.min(100, (subtotal / FREE_SHIPPING_FROM) * 100)
  return (
    <div className="rounded-xl bg-zinc-50 p-3 text-xs">
      <div className="mb-2 flex items-center gap-2 font-medium text-zinc-700">
        <Truck size={15} className={missing <= 0 ? 'text-emerald-600' : 'text-zinc-400'} />
        {missing <= 0 ? (
          <span className="text-emerald-700">¡Tenés envío gratis!</span>
        ) : (
          <span>
            Te faltan <b>{money(missing)}</b> para el envío gratis
          </span>
        )}
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-zinc-200">
        <div
          className={`h-full rounded-full transition-all duration-500 ${missing <= 0 ? 'bg-emerald-500' : 'bg-brand-500'}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

export function CartDrawer() {
  const { cartOpen, setCartOpen } = useUI()
  const { cart, setQty, remove } = useCart()
  const navigate = useNavigate()

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setCartOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [setCartOpen])

  if (!cartOpen) return null
  const items = cart?.items ?? []

  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 animate-fade-in bg-ink/30 backdrop-blur-sm" onClick={() => setCartOpen(false)} />
      <aside className="absolute inset-y-0 right-0 flex w-full max-w-md animate-slide-in flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-4">
          <h2 className="text-lg font-bold">
            Tu carrito{' '}
            {cart && cart.item_count > 0 && (
              <span className="text-sm font-medium text-zinc-400">({pluralize(cart.item_count, 'producto', 'productos')})</span>
            )}
          </h2>
          <button onClick={() => setCartOpen(false)} className="rounded-full p-2 hover:bg-zinc-100" aria-label="Cerrar">
            <X size={20} />
          </button>
        </div>

        {items.length === 0 ? (
          <div className="flex flex-1 items-center justify-center">
            <EmptyState icon={<ShoppingBag size={28} />} title="Tu carrito está vacío">
              Explorá el catálogo o pedile una recomendación a Nova.
              <div className="mt-4">
                <Button variant="secondary" onClick={() => setCartOpen(false)}>
                  Seguir comprando
                </Button>
              </div>
            </EmptyState>
          </div>
        ) : (
          <>
            <ul className="thin-scroll flex-1 divide-y divide-zinc-100 overflow-y-auto px-5">
              {items.map((line) => (
                <li key={line.product.product_id} className="flex gap-3 py-4">
                  <Link to={`/producto/${line.product.product_id}`} onClick={() => setCartOpen(false)}>
                    <ProductImage category={line.product.category} className="size-20 shrink-0 rounded-xl" iconSize={30} />
                  </Link>
                  <div className="flex min-w-0 flex-1 flex-col">
                    <div className="flex items-start justify-between gap-2">
                      <Link
                        to={`/producto/${line.product.product_id}`}
                        onClick={() => setCartOpen(false)}
                        className="line-clamp-2 text-sm font-semibold leading-snug hover:text-brand-700"
                      >
                        {line.product.name}
                      </Link>
                      <button
                        onClick={() => remove.mutate(line.product.product_id)}
                        className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-rose-50 hover:text-rose-600"
                        aria-label="Quitar"
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                    <span className="text-xs text-zinc-500">{money(line.product.price)} c/u</span>
                    {line.issue && (
                      <span className="mt-1 flex items-center gap-1 text-xs font-medium text-amber-700">
                        <AlertTriangle size={12} /> {line.issue}
                      </span>
                    )}
                    <div className="mt-auto flex items-center justify-between pt-2">
                      <QuantityStepper
                        small
                        value={line.quantity}
                        max={Math.max(line.product.available_qty, 1)}
                        disabled={setQty.isPending}
                        onChange={(quantity) => setQty.mutate({ productId: line.product.product_id, quantity })}
                      />
                      <span className="font-bold">{money(line.line_total)}</span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
            <div className="space-y-3 border-t border-zinc-100 p-5">
              <FreeShippingBar subtotal={cart!.subtotal} />
              <div className="flex items-center justify-between">
                <span className="text-zinc-500">Subtotal</span>
                <span className="text-xl font-bold">{money(cart!.subtotal)}</span>
              </div>
              <Button
                className="w-full py-3.5 text-base"
                disabled={cart!.has_issues}
                onClick={() => {
                  setCartOpen(false)
                  navigate('/checkout')
                }}
              >
                Ir a pagar
              </Button>
              {cart!.has_issues && (
                <p className="text-center text-xs text-amber-700">Ajustá los productos marcados para continuar.</p>
              )}
            </div>
          </>
        )}
      </aside>
    </div>
  )
}
