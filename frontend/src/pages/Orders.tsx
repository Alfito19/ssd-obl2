import { useQuery } from '@tanstack/react-query'
import { CircleCheck, Package, Store, Truck } from 'lucide-react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ProductImage } from '../components/ProductImage'
import { Button, EmptyState, Skeleton } from '../components/ui'
import { api, ApiError } from '../lib/api'
import { dateTime, money, pluralize } from '../lib/format'
import type { Order } from '../lib/types'

/** Confirmación de una compra recién hecha o detalle de una orden. */
export function OrderPage() {
  const { number = '' } = useParams()
  const justPlaced = Boolean((useLocation().state as { justPlaced?: boolean } | null)?.justPlaced)
  const order = useQuery({ queryKey: ['order', number], queryFn: () => api.order(number), retry: false })

  if (order.isLoading) return <div className="mx-auto max-w-2xl px-4 py-10"><Skeleton className="h-96" /></div>
  if (!order.data)
    return (
      <EmptyState icon={<Package size={28} />} title="Orden no encontrada">
        {order.error instanceof ApiError ? order.error.message : ''}
      </EmptyState>
    )
  const o = order.data

  return (
    <div className="mx-auto max-w-2xl px-4 py-10">
      {justPlaced && (
        <div className="mb-8 text-center">
          <div className="mx-auto flex size-20 animate-pop items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
            <CircleCheck size={44} />
          </div>
          <h1 className="mt-4 text-3xl font-bold tracking-tight">¡Gracias por tu compra, {o.customer_name.split(' ')[0]}!</h1>
          <p className="mt-2 text-zinc-500">
            Te enviamos el detalle a <b className="text-zinc-700">{o.customer_email}</b> <span className="text-xs">(simulado)</span>
          </p>
        </div>
      )}
      <OrderCard o={o} expanded />
      <div className="mt-6 flex justify-center gap-3">
        <Link to="/ordenes"><Button variant="secondary">Ver mis compras</Button></Link>
        <Link to="/productos"><Button>Seguir comprando</Button></Link>
      </div>
    </div>
  )
}

export function OrdersPage() {
  const orders = useQuery({ queryKey: ['orders'], queryFn: api.orders })
  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="mb-6 text-3xl font-bold tracking-tight">Mis compras</h1>
      {orders.isLoading ? (
        <Skeleton className="h-64" />
      ) : !orders.data?.length ? (
        <EmptyState icon={<Package size={28} />} title="Todavía no hiciste compras">
          Cuando compres algo, lo vas a ver acá.
          <div className="mt-4"><Link to="/productos"><Button>Explorar productos</Button></Link></div>
        </EmptyState>
      ) : (
        <div className="space-y-4">
          {orders.data.map((o) => (
            <Link key={o.order_number} to={`/orden/${o.order_number}`} className="block transition hover:-translate-y-0.5">
              <OrderCard o={o} />
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

function OrderCard({ o, expanded }: { o: Order; expanded?: boolean }) {
  const units = o.items.reduce((n, i) => n + i.quantity, 0)
  return (
    <article className="overflow-hidden rounded-2xl bg-white ring-1 ring-zinc-200">
      <header className="flex flex-wrap items-center justify-between gap-2 bg-zinc-50 px-5 py-3 text-sm">
        <div>
          <span className="text-zinc-500">Orden </span>
          <span className="font-mono font-bold">{o.order_number}</span>
        </div>
        <span className="text-zinc-500">{dateTime(o.created_at)}</span>
        <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">Confirmada</span>
      </header>
      <div className="p-5">
        <ul className="space-y-3">
          {(expanded ? o.items : o.items.slice(0, 3)).map((i) => (
            <li key={i.product_id} className="flex items-center gap-3 text-sm">
              <div className="size-12 shrink-0 overflow-hidden rounded-lg">
                <ProductImage category={i.category ?? ''} className="size-12" iconSize={20} />
              </div>
              <span className="flex-1">{i.quantity} × {i.product_name}</span>
              <span className="font-medium">{money(i.line_total)}</span>
            </li>
          ))}
        </ul>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-zinc-100 pt-4 text-sm">
          <span className="flex items-center gap-2 text-zinc-600">
            {o.delivery_method === 'pickup' ? <Store size={16} /> : <Truck size={16} />}
            {o.delivery_method === 'pickup' ? `Retiro en ${o.pickup_warehouse}` : `Envío a ${o.shipping_address}, ${o.shipping_city}`}
          </span>
          <span className="text-zinc-500">
            {pluralize(units, 'unidad', 'unidades')} ·{' '}
            <b className="text-lg text-ink">{money(o.total)}</b>
          </span>
        </div>
        {expanded && (
          <dl className="mt-3 space-y-1 text-xs text-zinc-500">
            <div>Subtotal {money(o.subtotal)} · Envío {o.shipping_cost ? money(o.shipping_cost) : 'gratis'}</div>
            <div>Pago: {o.payment_method === 'simulated_card' ? 'tarjeta (simulada)' : 'al recibir'}</div>
          </dl>
        )}
      </div>
    </article>
  )
}
