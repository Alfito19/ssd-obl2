import { useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CreditCard, Lock, ShoppingBag, Store, Truck, Wallet, X } from 'lucide-react'
import { useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FreeShippingBar } from '../components/CartDrawer'
import { ProductImage } from '../components/ProductImage'
import { Button, EmptyState, Skeleton } from '../components/ui'
import { useUI } from '../context/ui'
import { api, ApiError } from '../lib/api'
import { money } from '../lib/format'
import type { CheckoutRequest, DeliveryMethod, PaymentMethod } from '../lib/types'

const FORM_KEY = 'mercanova.checkout-contact'

export function Checkout() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { toast } = useUI()
  // Recordamos los datos de contacto para la próxima compra (menos fricción)
  const saved = useMemo(() => JSON.parse(localStorage.getItem(FORM_KEY) ?? '{}'), [])
  const [form, setForm] = useState({
    customer_name: saved.customer_name ?? '',
    customer_email: saved.customer_email ?? '',
    customer_phone: saved.customer_phone ?? '',
    shipping_address: saved.shipping_address ?? '',
    shipping_city: saved.shipping_city ?? '',
  })
  const [delivery, setDelivery] = useState<DeliveryMethod>('shipping')
  const [warehouse, setWarehouse] = useState('')
  const [payment, setPayment] = useState<PaymentMethod>('simulated_card')
  const [confirming, setConfirming] = useState(false)
  const [placing, setPlacing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Misma clave mientras el usuario está en esta pantalla: un doble clic no duplica la orden
  const idempotencyKey = useRef(crypto.randomUUID())

  const warehouses = useQuery({ queryKey: ['warehouses'], queryFn: api.warehouses, staleTime: Infinity })
  const summary = useQuery({
    queryKey: ['checkout-summary', delivery, warehouse],
    queryFn: () => api.checkoutSummary(delivery, delivery === 'pickup' ? warehouse || undefined : undefined),
  })

  const field = (key: keyof typeof form) => ({
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value })),
  })

  const review = (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    if (delivery === 'pickup' && !warehouse) return setError('Elegí el local donde vas a retirar.')
    setConfirming(true)
  }

  const placeOrder = async () => {
    setPlacing(true)
    setError(null)
    const body: CheckoutRequest = {
      customer_name: form.customer_name,
      customer_email: form.customer_email,
      customer_phone: form.customer_phone || undefined,
      delivery_method: delivery,
      payment_method: payment,
      ...(delivery === 'shipping'
        ? { shipping_address: form.shipping_address, shipping_city: form.shipping_city }
        : { pickup_warehouse_id: warehouse }),
    }
    try {
      const order = await api.placeOrder(body, idempotencyKey.current)
      localStorage.setItem(FORM_KEY, JSON.stringify(form))
      qc.invalidateQueries({ queryKey: ['cart'] })
      qc.invalidateQueries({ queryKey: ['orders'] })
      qc.invalidateQueries({ queryKey: ['products'] })
      qc.invalidateQueries({ queryKey: ['product'] })
      navigate(`/orden/${order.order_number}`, { state: { justPlaced: true } })
    } catch (err) {
      setConfirming(false)
      idempotencyKey.current = crypto.randomUUID()
      const problems = (err as ApiError).details?.problems as { message: string }[] | undefined
      setError(
        problems?.length
          ? `${(err as ApiError).message}: ${problems.map((p) => p.message).join(' · ')}`
          : err instanceof ApiError
            ? err.message
            : 'No pudimos registrar la compra.',
      )
      qc.invalidateQueries({ queryKey: ['checkout-summary'] })
      qc.invalidateQueries({ queryKey: ['cart'] })
      toast({ kind: 'error', message: 'No se pudo completar la compra' })
    } finally {
      setPlacing(false)
    }
  }

  if (summary.isLoading)
    return (
      <div className="mx-auto max-w-6xl px-4 py-10">
        <Skeleton className="h-[500px]" />
      </div>
    )

  const s = summary.data
  if (!s || s.cart.items.length === 0)
    return (
      <EmptyState icon={<ShoppingBag size={28} />} title="No hay nada para pagar">
        Tu carrito está vacío.{' '}
        <Link to="/productos" className="font-semibold text-brand-600">Explorar productos</Link>
      </EmptyState>
    )

  const pickupWarehouse = warehouses.data?.find((w) => w.warehouse_id === warehouse)

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="mb-6 text-3xl font-bold tracking-tight">Finalizar compra</h1>
      <form onSubmit={review} className="grid gap-8 lg:grid-cols-[1fr_380px]">
        <div className="space-y-6">
          <Section n={1} title="Tus datos">
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Nombre y apellido" required minLength={2} autoComplete="name" {...field('customer_name')} />
              <Input label="Email" type="email" required autoComplete="email" {...field('customer_email')} />
              <Input label="Teléfono (opcional)" type="tel" autoComplete="tel" {...field('customer_phone')} />
            </div>
          </Section>

          <Section n={2} title="Entrega">
            <div className="grid gap-3 sm:grid-cols-2">
              <Choice active={delivery === 'shipping'} onClick={() => setDelivery('shipping')} icon={<Truck size={20} />} title="Envío a domicilio" text={s.cart.subtotal >= 150 ? 'Gratis' : 'USD 9.90 · gratis desde USD 150'} />
              <Choice active={delivery === 'pickup'} onClick={() => setDelivery('pickup')} icon={<Store size={20} />} title="Retiro en local" text="Gratis · 5 locales" />
            </div>
            {delivery === 'shipping' ? (
              <div className="mt-4 grid gap-3 sm:grid-cols-[2fr_1fr]">
                <Input label="Dirección" required autoComplete="street-address" {...field('shipping_address')} />
                <Input label="Ciudad" required autoComplete="address-level2" {...field('shipping_city')} />
              </div>
            ) : (
              <div className="mt-4 grid gap-2 sm:grid-cols-2">
                {warehouses.data?.filter((w) => w.pickup_enabled).map((w) => (
                  <label
                    key={w.warehouse_id}
                    className={`flex cursor-pointer items-center gap-3 rounded-xl p-3 text-sm ring-1 transition ${warehouse === w.warehouse_id ? 'bg-brand-50 ring-2 ring-brand-500' : 'bg-white ring-zinc-200 hover:ring-zinc-300'}`}
                  >
                    <input type="radio" name="wh" className="accent-brand-600" checked={warehouse === w.warehouse_id} onChange={() => setWarehouse(w.warehouse_id)} />
                    <div>
                      <div className="font-semibold">{w.name}</div>
                      <div className="text-xs text-zinc-500">{w.city}, {w.department}</div>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </Section>

          <Section n={3} title="Pago">
            <div className="mb-3 flex items-start gap-2 rounded-xl bg-amber-50 p-3 text-xs text-amber-800 ring-1 ring-amber-200">
              <Lock size={14} className="mt-0.5 shrink-0" />
              Esto es un prototipo: <b>no se cobra nada</b> y no te vamos a pedir datos de tarjeta.
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Choice active={payment === 'simulated_card'} onClick={() => setPayment('simulated_card')} icon={<CreditCard size={20} />} title="Tarjeta (simulada)" text="Pago aprobado automáticamente" />
              <Choice active={payment === 'cash_on_delivery'} onClick={() => setPayment('cash_on_delivery')} icon={<Wallet size={20} />} title="Pago al recibir" text="Efectivo o POS al entregar" />
            </div>
          </Section>
        </div>

        <aside className="lg:sticky lg:top-32 lg:self-start">
          <div className="space-y-4 rounded-2xl bg-white p-5 ring-1 ring-zinc-200">
            <h2 className="font-bold">Resumen</h2>
            <ul className="space-y-3">
              {s.cart.items.map((line) => (
                <li key={line.product.product_id} className="flex items-center gap-3 text-sm">
                  <ProductImage category={line.product.category} className="size-12 shrink-0 rounded-lg" iconSize={20} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium">{line.product.name}</div>
                    <div className="text-xs text-zinc-500">{line.quantity} × {money(line.product.price)}</div>
                  </div>
                  <span className="font-semibold">{money(line.line_total)}</span>
                </li>
              ))}
            </ul>
            {delivery === 'shipping' && <FreeShippingBar subtotal={s.cart.subtotal} />}
            <dl className="space-y-1.5 border-t border-zinc-100 pt-4 text-sm">
              <Row label="Subtotal" value={money(s.cart.subtotal)} />
              <Row label="Envío" value={s.shipping_cost ? money(s.shipping_cost) : 'Gratis'} />
              <div className="flex justify-between pt-2 text-lg font-bold">
                <dt>Total</dt>
                <dd>{money(s.total)}</dd>
              </div>
            </dl>
            {s.issues.length > 0 && (
              <div className="space-y-1 rounded-xl bg-amber-50 p-3 text-xs text-amber-800">
                {s.issues.map((i) => (
                  <div key={i} className="flex gap-1.5"><AlertTriangle size={13} className="mt-0.5 shrink-0" /> {i}</div>
                ))}
              </div>
            )}
            {error && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
            <Button type="submit" className="w-full py-3.5 text-base" disabled={!s.can_checkout}>
              Revisar y confirmar
            </Button>
          </div>
        </aside>
      </form>

      {confirming && (
        <ConfirmModal onClose={() => setConfirming(false)}>
          <h2 className="text-xl font-bold">¿Confirmás tu compra?</h2>
          <p className="mt-1 text-sm text-zinc-500">Revisá los datos antes de confirmar.</p>
          <ul className="mt-4 space-y-1 text-sm">
            {s.cart.items.map((l) => (
              <li key={l.product.product_id} className="flex justify-between gap-4">
                <span className="truncate">{l.quantity} × {l.product.name}</span>
                <span className="font-medium">{money(l.line_total)}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-4 space-y-1 rounded-xl bg-zinc-50 p-4 text-sm">
            <Row label="Entrega" value={delivery === 'shipping' ? `${form.shipping_address}, ${form.shipping_city}` : `Retiro en ${pickupWarehouse?.name}`} />
            <Row label="Pago" value={payment === 'simulated_card' ? 'Tarjeta (simulada)' : 'Al recibir'} />
            <Row label="Envío" value={s.shipping_cost ? money(s.shipping_cost) : 'Gratis'} />
            <div className="flex justify-between border-t border-zinc-200 pt-2 text-base font-bold">
              <dt>Total</dt>
              <dd>{money(s.total)}</dd>
            </div>
          </dl>
          <div className="mt-6 flex gap-3">
            <Button variant="secondary" className="flex-1" onClick={() => setConfirming(false)} disabled={placing}>
              Volver
            </Button>
            <Button className="flex-1" onClick={() => void placeOrder()} loading={placing}>
              Confirmar compra
            </Button>
          </div>
        </ConfirmModal>
      )}
    </div>
  )
}

function Section({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl bg-white p-5 ring-1 ring-zinc-200">
      <h2 className="mb-4 flex items-center gap-3 font-bold">
        <span className="flex size-7 items-center justify-center rounded-full bg-ink text-xs text-white">{n}</span>
        {title}
      </h2>
      {children}
    </section>
  )
}

function Input({ label, ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-zinc-700">{label}</span>
      <input {...props} className="h-11 w-full rounded-xl bg-zinc-50 px-3 outline-none ring-1 ring-zinc-200 transition focus:bg-white focus:ring-2 focus:ring-brand-500" />
    </label>
  )
}

function Choice({ active, onClick, icon, title, text }: { active: boolean; onClick: () => void; icon: ReactNode; title: string; text: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center gap-3 rounded-xl p-4 text-left transition ${active ? 'bg-brand-50 ring-2 ring-brand-500' : 'bg-white ring-1 ring-zinc-200 hover:ring-zinc-300'}`}
    >
      <span className={active ? 'text-brand-600' : 'text-zinc-400'}>{icon}</span>
      <span>
        <span className="block text-sm font-semibold">{title}</span>
        <span className="block text-xs text-zinc-500">{text}</span>
      </span>
    </button>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-zinc-500">{label}</dt>
      <dd className="text-right font-medium">{value}</dd>
    </div>
  )
}

function ConfirmModal({ children, onClose }: { children: ReactNode; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 animate-fade-in bg-ink/40 backdrop-blur-sm" onClick={onClose} />
      <div role="dialog" aria-modal className="relative w-full max-w-md animate-pop rounded-3xl bg-white p-6 shadow-2xl">
        <button onClick={onClose} className="absolute right-4 top-4 rounded-full p-1.5 text-zinc-400 hover:bg-zinc-100" aria-label="Cerrar">
          <X size={18} />
        </button>
        {children}
      </div>
    </div>
  )
}
