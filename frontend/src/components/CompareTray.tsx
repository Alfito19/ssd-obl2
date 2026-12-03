import { Scale, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useCompare } from '../context/compare'
import { ProductImage } from './ProductImage'
import { Button } from './ui'

export function CompareTray() {
  const { items, toggle, clear } = useCompare()
  const navigate = useNavigate()
  if (items.length === 0) return null

  return (
    <div className="fixed bottom-5 left-1/2 z-40 w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2 animate-fade-in">
      <div className="flex items-center gap-3 rounded-2xl bg-white p-3 shadow-2xl ring-1 ring-zinc-200">
        <Scale size={20} className="ml-1 shrink-0 text-brand-600" />
        <div className="flex flex-1 gap-2 overflow-x-auto">
          {items.map((p) => (
            <div key={p.product_id} className="group relative shrink-0" title={p.name}>
              <ProductImage category={p.category} className="size-11 rounded-lg" iconSize={20} />
              <button
                onClick={() => toggle(p)}
                className="absolute -right-1.5 -top-1.5 hidden rounded-full bg-ink p-0.5 text-white group-hover:block"
                aria-label={`Quitar ${p.name}`}
              >
                <X size={11} />
              </button>
            </div>
          ))}
          {items.length < 2 && <span className="self-center text-xs text-zinc-500">Elegí al menos 2 productos</span>}
        </div>
        <button onClick={clear} className="text-xs font-medium text-zinc-500 hover:text-ink">
          Limpiar
        </button>
        <Button
          disabled={items.length < 2}
          onClick={() => navigate(`/comparar?ids=${items.map((p) => p.product_id).join(',')}`)}
        >
          Comparar ({items.length})
        </Button>
      </div>
    </div>
  )
}
