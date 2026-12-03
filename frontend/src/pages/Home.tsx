import { useQuery } from '@tanstack/react-query'
import { ArrowRight, BadgePercent, ShieldCheck, Sparkles, Store, Truck } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { MicButton } from '../components/MicButton'
import { ProductCard } from '../components/ProductCard'
import { ProductImage } from '../components/ProductImage'
import { Skeleton } from '../components/ui'
import { useChat } from '../context/chat'
import { api } from '../lib/api'
import { categoryEs } from '../lib/format'

const EXAMPLES = [
  'Auriculares cómodos para videollamadas, hasta USD 200',
  'Una notebook para programar que no pese mucho',
  'Monitor para editar fotos',
  'Router para una casa grande',
]

export function Home() {
  const { ask } = useChat()
  const [text, setText] = useState('')
  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: Infinity })
  const deals = useQuery({
    queryKey: ['products', 'deals'],
    queryFn: () => api.products({ sort: 'discount', in_stock: true, page_size: 8 }),
  })
  const top = useQuery({
    queryKey: ['products', 'top'],
    queryFn: () => api.products({ sort: 'rating', in_stock: true, page_size: 8 }),
  })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (text.trim()) {
      ask(text)
      setText('')
    }
  }

  return (
    <div>
      {/* Hero: el buscador ES el asistente */}
      <section className="relative overflow-hidden bg-ink text-white">
        <div className="absolute -left-32 -top-32 size-96 rounded-full bg-brand-600/40 blur-3xl" />
        <div className="absolute -bottom-40 right-0 size-[28rem] rounded-full bg-mint-500/25 blur-3xl" />
        <div className="relative mx-auto max-w-4xl px-4 py-16 text-center sm:py-24">
          <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-brand-100 ring-1 ring-white/15">
            <Sparkles size={14} /> Nuevo: comprá con la ayuda de Nova, nuestro asistente con IA
          </span>
          <h1 className="mt-6 text-4xl font-extrabold tracking-tight sm:text-6xl">
            Contanos qué necesitás.
            <br />
            <span className="bg-linear-to-r from-brand-300 to-mint-400 bg-clip-text text-transparent">Nova encuentra lo ideal.</span>
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-zinc-300">
            Sin saber de modelos ni specs: describí para qué lo querés y cuánto querés gastar. Te recomendamos, comparamos y te
            ayudamos a comprar.
          </p>

          <form onSubmit={submit} className="mx-auto mt-8 flex max-w-2xl items-center gap-2 rounded-2xl bg-white p-2 shadow-2xl shadow-brand-900/40">
            <Sparkles size={20} className="ml-3 shrink-0 text-brand-500" />
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Ej: necesito un monitor para programar, hasta USD 400"
              className="h-12 min-w-0 flex-1 bg-transparent text-base text-ink outline-none placeholder:text-zinc-400"
            />
            <MicButton onText={ask} className="relative size-11" />
            <button className="flex h-12 items-center gap-2 rounded-xl bg-brand-600 px-5 font-semibold transition hover:bg-brand-500">
              <span className="hidden sm:inline">Preguntar</span>
              <ArrowRight size={18} />
            </button>
          </form>

          <div className="mt-5 flex flex-wrap justify-center gap-2">
            {EXAMPLES.map((e) => (
              <button
                key={e}
                onClick={() => ask(e)}
                className="rounded-full bg-white/10 px-3 py-1.5 text-xs text-zinc-200 ring-1 ring-white/15 transition hover:bg-white/20"
              >
                {e}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Beneficios */}
      <section className="border-b border-zinc-200 bg-white">
        <div className="mx-auto grid max-w-7xl grid-cols-2 gap-4 px-4 py-5 text-sm md:grid-cols-4">
          <Perk icon={<Truck size={20} />} title="Envío gratis" text="en compras desde USD 150" />
          <Perk icon={<Store size={20} />} title="Retiro sin costo" text="en 5 locales del país" />
          <Perk icon={<ShieldCheck size={20} />} title="Stock real" text="precios y disponibilidad al día" />
          <Perk icon={<BadgePercent size={20} />} title="Ofertas" text="hasta 30% OFF en tecnología" />
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-14 px-4 py-12">
        <section>
          <SectionTitle title="Explorá por categoría" />
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 lg:grid-cols-6">
            {categories.isLoading
              ? Array.from({ length: 12 }, (_, i) => <Skeleton key={i} className="h-32" />)
              : categories.data?.map((c) => (
                  <Link
                    key={c.category}
                    to={`/productos?category=${encodeURIComponent(c.category)}`}
                    className="group overflow-hidden rounded-2xl bg-white ring-1 ring-zinc-200 transition hover:-translate-y-0.5 hover:shadow-lg"
                  >
                    <ProductImage category={c.category} className="h-20 transition group-hover:scale-105" iconSize={34} />
                    <div className="px-3 py-2.5">
                      <div className="truncate text-sm font-semibold">{categoryEs(c.category)}</div>
                      <div className="text-xs text-zinc-500">{c.product_count} productos</div>
                    </div>
                  </Link>
                ))}
          </div>
        </section>

        <ProductRow title="Ofertas de la semana" link="/productos?sort=discount" loading={deals.isLoading} items={deals.data?.items} />
        <ProductRow title="Los mejor valorados" link="/productos?sort=rating" loading={top.isLoading} items={top.data?.items} />
      </div>
    </div>
  )
}

function Perk({ icon, title, text }: { icon: React.ReactNode; title: string; text: string }) {
  return (
    <div className="flex items-center gap-3">
      <div className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600">{icon}</div>
      <div className="leading-tight">
        <div className="font-semibold">{title}</div>
        <div className="text-xs text-zinc-500">{text}</div>
      </div>
    </div>
  )
}

function SectionTitle({ title, link }: { title: string; link?: string }) {
  return (
    <div className="mb-5 flex items-end justify-between">
      <h2 className="text-2xl font-bold tracking-tight">{title}</h2>
      {link && (
        <Link to={link} className="flex items-center gap-1 text-sm font-semibold text-brand-600 hover:text-brand-800">
          Ver todo <ArrowRight size={15} />
        </Link>
      )}
    </div>
  )
}

function ProductRow({
  title,
  link,
  loading,
  items,
}: {
  title: string
  link: string
  loading: boolean
  items?: import('../lib/types').ProductSummary[]
}) {
  return (
    <section>
      <SectionTitle title={title} link={link} />
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-4">
        {loading
          ? Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-96" />)
          : items?.slice(0, 8).map((p) => <ProductCard key={p.product_id} p={p} />)}
      </div>
    </section>
  )
}
