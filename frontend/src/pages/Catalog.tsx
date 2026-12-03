import { useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, PackageSearch, SlidersHorizontal, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ProductCard } from '../components/ProductCard'
import { Button, EmptyState, Skeleton } from '../components/ui'
import { useChat } from '../context/chat'
import { api } from '../lib/api'
import { categoryEs, pluralize } from '../lib/format'
import type { ProductSummary } from '../lib/types'

const SORTS: Record<string, string> = {
  relevance: 'Destacados',
  price_asc: 'Menor precio',
  price_desc: 'Mayor precio',
  rating: 'Mejor valorados',
  discount: 'Mayor descuento',
  newest: 'Más nuevos',
}
const PAGE_SIZE = 24

/**
 * Dos modos con la misma UI:
 *  - /productos  → catálogo con filtros estructurados (RF-01)
 *  - /buscar?q=  → búsqueda en lenguaje natural, híbrida semántica + palabras (RF-02)
 */
export function Catalog({ mode }: { mode: 'browse' | 'search' }) {
  const [params, setParams] = useSearchParams()
  const { ask } = useChat()
  const [filtersOpen, setFiltersOpen] = useState(false)

  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  const sort = params.get('sort') ?? 'relevance'
  const maxPrice = params.get('max_price') ? Number(params.get('max_price')) : undefined
  const inStock = params.get('in_stock') === 'true'
  const page = Number(params.get('page') ?? 1)

  const set = (key: string, value: string | undefined) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next)
  }

  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: Infinity })
  const browse = useQuery({
    queryKey: ['products', { category, sort, maxPrice, inStock, page }],
    queryFn: () => api.products({ category, sort, max_price: maxPrice, in_stock: inStock, page, page_size: PAGE_SIZE }),
    enabled: mode === 'browse',
  })
  const search = useQuery({
    queryKey: ['search', { q, category, maxPrice, inStock }],
    queryFn: () => api.search({ q, category: category || undefined, max_price: maxPrice, in_stock: inStock, limit: 24 }),
    enabled: mode === 'search' && q.length >= 2,
  })

  const loading = mode === 'browse' ? browse.isLoading : search.isLoading
  const items: ProductSummary[] = mode === 'browse' ? (browse.data?.items ?? []) : (search.data?.items.map((h) => h.product) ?? [])
  const total = mode === 'browse' ? (browse.data?.total ?? 0) : items.length
  const pages = Math.ceil(total / PAGE_SIZE)

  const title = mode === 'search' ? `Resultados para “${q}”` : category ? categoryEs(category) : 'Todos los productos'

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
          {!loading && <p className="mt-1 text-sm text-zinc-500">{pluralize(total, 'producto', 'productos')}</p>}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" className="lg:hidden" onClick={() => setFiltersOpen((v) => !v)}>
            <SlidersHorizontal size={16} /> Filtros
          </Button>
          {mode === 'browse' && (
            <select
              value={sort}
              onChange={(e) => set('sort', e.target.value)}
              className="h-10 rounded-xl bg-white px-3 text-sm font-medium ring-1 ring-zinc-200 outline-none focus:ring-brand-400"
            >
              {Object.entries(SORTS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {mode === 'search' && (
        <div className="mb-6 flex flex-col items-start gap-3 rounded-2xl bg-linear-to-r from-brand-50 to-mint-500/10 p-4 ring-1 ring-brand-100 sm:flex-row sm:items-center">
          <Sparkles className="shrink-0 text-brand-600" />
          <p className="flex-1 text-sm text-zinc-700">
            Ordenamos los resultados por lo que <b>quisiste decir</b>, no solo por palabras exactas. ¿Querés que Nova te recomiende
            y explique cuál conviene?
          </p>
          <Button onClick={() => ask(q)}>Preguntale a Nova</Button>
        </div>
      )}

      <div className="flex gap-8">
        <aside className={`${filtersOpen ? 'block' : 'hidden'} w-full shrink-0 lg:block lg:w-56`}>
          <div className="sticky top-32 space-y-6 rounded-2xl bg-white p-4 ring-1 ring-zinc-200 lg:bg-transparent lg:p-0 lg:ring-0">
            <FilterGroup title="Categoría">
              <FilterOption active={!category} onClick={() => set('category', undefined)}>
                Todas
              </FilterOption>
              {categories.data?.map((c) => (
                <FilterOption key={c.category} active={category === c.category} onClick={() => set('category', c.category)}>
                  {categoryEs(c.category)}
                </FilterOption>
              ))}
            </FilterGroup>
            <FilterGroup title="Precio máximo">
              {[100, 250, 500, 1000].map((v) => (
                <FilterOption key={v} active={maxPrice === v} onClick={() => set('max_price', maxPrice === v ? undefined : String(v))}>
                  Hasta USD {v.toLocaleString('es-UY')}
                </FilterOption>
              ))}
            </FilterGroup>
            <label className="flex cursor-pointer items-center gap-3 text-sm font-medium">
              <input
                type="checkbox"
                checked={inStock}
                onChange={(e) => set('in_stock', e.target.checked ? 'true' : undefined)}
                className="size-4 accent-brand-600"
              />
              Solo con stock
            </label>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          {loading ? (
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
              {Array.from({ length: 6 }, (_, i) => (
                <Skeleton key={i} className="h-96" />
              ))}
            </div>
          ) : items.length === 0 ? (
            <EmptyState icon={<PackageSearch size={28} />} title="No encontramos productos">
              Probá con otros filtros o describile a Nova lo que necesitás.
              {q && (
                <div className="mt-4">
                  <Button onClick={() => ask(q)}>
                    <Sparkles size={16} /> Preguntale a Nova
                  </Button>
                </div>
              )}
            </EmptyState>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
                {items.map((p) => (
                  <ProductCard key={p.product_id} p={p} />
                ))}
              </div>
              {mode === 'browse' && pages > 1 && (
                <div className="mt-8 flex items-center justify-center gap-3">
                  <Button variant="secondary" disabled={page <= 1} onClick={() => set('page', String(page - 1))}>
                    <ChevronLeft size={16} /> Anterior
                  </Button>
                  <span className="text-sm text-zinc-500">
                    Página {page} de {pages}
                  </span>
                  <Button variant="secondary" disabled={page >= pages} onClick={() => set('page', String(page + 1))}>
                    Siguiente <ChevronRight size={16} />
                  </Button>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}

function FilterGroup({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-zinc-400">{title}</h3>
      <div className="flex flex-col items-start gap-0.5">{children}</div>
    </div>
  )
}

function FilterOption({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      className={`w-full rounded-lg px-2.5 py-1.5 text-left text-sm transition ${
        active ? 'bg-brand-50 font-semibold text-brand-700' : 'text-zinc-600 hover:bg-zinc-100'
      }`}
    >
      {children}
    </button>
  )
}
