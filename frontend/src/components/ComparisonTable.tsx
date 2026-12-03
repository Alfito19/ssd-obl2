import { Link } from 'react-router-dom'
import type { Comparison } from '../lib/types'
import { ProductImage } from './ProductImage'

const KEY_ROWS = ['Precio', 'Rating', 'Stock disponible', 'Garantía']

/** Tabla comparativa. `compact` (en el chat) muestra solo las filas clave y las que difieren. */
export function ComparisonTable({ data, compact }: { data: Comparison; compact?: boolean }) {
  let rows = data.rows.filter((r) => r.values.some((v) => v && v !== '-'))
  if (compact) {
    const differing = rows.filter((r) => !KEY_ROWS.includes(r.attribute) && new Set(r.values).size > 1 && r.group !== 'Uso')
    rows = [...rows.filter((r) => KEY_ROWS.includes(r.attribute)), ...differing.slice(0, 6)]
  }

  return (
    <div className="thin-scroll overflow-x-auto rounded-xl ring-1 ring-zinc-200">
      <table className="w-full border-collapse text-left text-xs">
        <thead>
          <tr className="bg-zinc-50">
            <th className="sticky left-0 z-10 bg-zinc-50 p-2.5" />
            {data.products.map((p) => (
              <th key={p.product_id} className="min-w-32 p-2.5 align-top font-semibold">
                {!compact && <ProductImage category={p.category} className="mb-2 h-20 rounded-lg" iconSize={30} />}
                <Link to={`/producto/${p.product_id}`} className="line-clamp-2 hover:text-brand-700">
                  {p.name}
                </Link>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const differs = new Set(r.values).size > 1
            return (
              <tr key={`${r.group}-${r.attribute}`} className="border-t border-zinc-100">
                <th className="sticky left-0 z-10 bg-white p-2.5 font-medium text-zinc-500">{r.attribute}</th>
                {r.values.map((v, i) => (
                  <td key={i} className={`p-2.5 align-top ${differs ? 'text-ink' : 'text-zinc-500'} ${r.attribute === 'Precio' ? 'font-bold' : ''}`}>
                    {v ?? '—'}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
