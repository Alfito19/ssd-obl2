import { Brain, ShieldCheck, TriangleAlert, Wrench } from 'lucide-react'
import type { Trace } from '../lib/types'

const TOOL_LABEL: Record<string, string> = {
  search_products: 'Buscó productos',
  get_product_details: 'Leyó la ficha',
  check_availability: 'Verificó precio y stock',
  compare_products: 'Comparó productos',
  get_related_products: 'Buscó relacionados',
  view_cart: 'Miró el carrito',
  add_to_cart: 'Agregó al carrito',
  update_cart_item: 'Modificó el carrito',
  list_my_orders: 'Consultó tus órdenes',
}

function argsText(args: Record<string, unknown> | undefined) {
  if (!args) return ''
  return Object.entries(args)
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : String(v)}`)
    .join(' · ')
}

/** Observabilidad: qué hizo el agente para responder (tools, tiempos, guardrails). */
export function TraceView({ trace }: { trace: Trace }) {
  return (
    <div className="mt-2 space-y-1.5 rounded-xl bg-zinc-50 p-3 text-[11px] text-zinc-600 ring-1 ring-zinc-200/70">
      <div className="flex justify-between font-semibold text-zinc-500">
        <span>Cómo lo resolvió</span>
        <span>
          {(trace.latency_ms / 1000).toFixed(1)}s · {trace.llm_calls} llamadas al modelo ·{' '}
          {(trace.input_tokens + trace.output_tokens).toLocaleString('es-UY')} tokens
        </span>
      </div>
      {trace.steps.map((s, i) => {
        if (s.type === 'llm')
          return (
            <div key={i} className="flex items-center gap-2 text-zinc-400">
              <Brain size={12} /> Modelo decide el siguiente paso <span className="ml-auto">{s.ms}ms</span>
            </div>
          )
        if (s.type === 'tool')
          return (
            <div key={i} className="flex items-start gap-2">
              <Wrench size={12} className={`mt-0.5 shrink-0 ${s.ok ? 'text-brand-500' : 'text-rose-500'}`} />
              <div className="min-w-0 flex-1">
                <span className="font-semibold text-zinc-700">{TOOL_LABEL[s.name ?? ''] ?? s.name}</span>{' '}
                <code className="text-zinc-400">{s.name}</code>
                <div className="truncate text-zinc-500" title={argsText(s.args)}>{argsText(s.args)}</div>
                {!s.ok && <div className="text-rose-600">{String((s.result as { message?: string })?.message ?? 'error')}</div>}
              </div>
              <span className="shrink-0 text-zinc-400">{s.ms}ms</span>
            </div>
          )
        return (
          <div key={i} className={`flex items-center gap-2 ${s.type === 'error' ? 'text-rose-600' : 'text-amber-700'}`}>
            {s.type === 'error' ? <TriangleAlert size={12} /> : <ShieldCheck size={12} />}
            {s.type === 'error' ? 'Error' : 'Guardrail'}: {s.name ?? String(s.message ?? '')}
          </div>
        )
      })}
    </div>
  )
}
