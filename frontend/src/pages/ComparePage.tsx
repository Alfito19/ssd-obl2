import { useQuery } from '@tanstack/react-query'
import { Scale, Sparkles } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { ComparisonTable } from '../components/ComparisonTable'
import { Button, EmptyState, Skeleton } from '../components/ui'
import { useChat } from '../context/chat'
import { useCart } from '../hooks/useCart'
import { api, ApiError } from '../lib/api'
import { money } from '../lib/format'

export function ComparePage() {
  const [params] = useSearchParams()
  const ids = (params.get('ids') ?? '').split(',').filter(Boolean)
  const { ask } = useChat()
  const { add } = useCart()
  const comparison = useQuery({
    queryKey: ['compare', ids],
    queryFn: () => api.compare(ids),
    enabled: ids.length >= 2,
    retry: false,
  })

  if (ids.length < 2 || comparison.isError)
    return (
      <EmptyState icon={<Scale size={28} />} title="Elegí productos para comparar">
        {comparison.error instanceof ApiError
          ? comparison.error.message
          : 'Marcá “Comparar” en al menos dos productos del catálogo, o pedile a Nova que compare por vos.'}
        <div className="mt-4">
          <Link to="/productos" className="font-semibold text-brand-600">Ir al catálogo</Link>
        </div>
      </EmptyState>
    )

  const data = comparison.data
  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Comparación</h1>
          <p className="mt-1 text-sm text-zinc-500">En negro, los atributos en los que difieren.</p>
        </div>
        {data && (
          <Button
            variant="secondary"
            onClick={() => ask(`Comparé ${data.products.map((p) => p.name).join(' y ')}. ¿Cuál me conviene y por qué?`)}
          >
            <Sparkles size={16} className="text-brand-600" /> ¿Cuál me conviene?
          </Button>
        )}
      </div>
      {!data ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <ComparisonTable data={data} />
          <div className="mt-4 grid gap-3" style={{ gridTemplateColumns: `repeat(${data.products.length}, minmax(0, 1fr))` }}>
            {data.products.map((p) => (
              <Button
                key={p.product_id}
                disabled={p.available_qty === 0}
                onClick={() => add.mutate({ productId: p.product_id, name: p.name })}
              >
                {p.available_qty === 0 ? 'Sin stock' : `Agregar · ${money(p.price)}`}
              </Button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
