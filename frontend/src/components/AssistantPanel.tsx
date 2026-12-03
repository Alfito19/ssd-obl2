import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowRight, Plus, RotateCcw, SendHorizontal, Sparkles, X } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useChat } from '../context/chat'
import { useUI } from '../context/ui'
import { useCart } from '../hooks/useCart'
import { api } from '../lib/api'
import { money } from '../lib/format'
import type { ChatMessage, ProductSummary, Trace } from '../lib/types'
import { ComparisonTable } from './ComparisonTable'
import { Markdown } from './Markdown'
import { MicButton } from './MicButton'
import { ProductImage } from './ProductImage'
import { TraceView } from './TraceView'
import { Rating, StockBadge } from './ui'

const STARTERS = [
  'Necesito auriculares cómodos para videollamadas, hasta USD 200',
  'Busco una notebook liviana para programar',
  'Quiero un monitor para diseño gráfico',
  '¿Qué dock me sirve para conectar dos monitores?',
]

const isMobile = () => window.innerWidth < 1024

export function AssistantPanel() {
  const { assistantOpen, setAssistantOpen } = useUI()
  const { messages, sending, ask, reset } = useChat()
  const [showTraces, setShowTraces] = useState(false)
  const [text, setText] = useState('')
  const scroller = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const traces = useQuery({ queryKey: ['traces'], queryFn: () => api.traces(50), enabled: showTraces })
  const traceById = new Map<number, Trace>((traces.data ?? []).map((t) => [t.id, t]))

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' })
  }, [messages.length, sending, showTraces])

  useEffect(() => {
    if (assistantOpen && !isMobile()) input.current?.focus()
  }, [assistantOpen])

  if (!assistantOpen) return null

  const send = (value: string) => {
    if (!value.trim()) return
    ask(value)
    setText('')
  }
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send(text)
    }
  }
  const last = messages.at(-1)
  const suggestions = !sending && last?.role === 'assistant' ? last.suggested_replies : []

  return (
    <aside className="fixed inset-y-0 right-0 z-40 flex w-full animate-slide-in flex-col border-l border-zinc-200 bg-white shadow-2xl lg:w-[440px] lg:shadow-xl">
      {/* Cabecera */}
      <div className="flex items-center gap-3 border-b border-zinc-100 px-4 py-3">
        <div className="flex size-10 items-center justify-center rounded-2xl bg-linear-to-br from-brand-500 to-mint-500 text-white shadow-md shadow-brand-500/30">
          <Sparkles size={20} />
        </div>
        <div className="flex-1 leading-tight">
          <div className="font-bold">Nova</div>
          <div className="text-xs text-zinc-500">Tu asistente de compras · IA</div>
        </div>
        <button
          onClick={() => setShowTraces((v) => !v)}
          title="Ver cómo resolvió cada respuesta (herramientas usadas)"
          className={`rounded-lg p-2 transition ${showTraces ? 'bg-brand-50 text-brand-600' : 'text-zinc-400 hover:bg-zinc-100 hover:text-ink'}`}
        >
          <Activity size={18} />
        </button>
        <button
          onClick={() => void reset()}
          title="Nueva conversación"
          className="rounded-lg p-2 text-zinc-400 transition hover:bg-zinc-100 hover:text-ink"
        >
          <RotateCcw size={18} />
        </button>
        <button onClick={() => setAssistantOpen(false)} className="rounded-lg p-2 text-zinc-400 transition hover:bg-zinc-100 hover:text-ink" aria-label="Cerrar">
          <X size={20} />
        </button>
      </div>

      {/* Conversación */}
      <div ref={scroller} className="thin-scroll flex-1 space-y-4 overflow-y-auto bg-linear-to-b from-zinc-50/60 to-white px-4 py-5">
        {messages.length === 0 && !sending && <Welcome onPick={send} />}
        {messages.map((m) =>
          m.role === 'user' ? (
            <div key={m.message_id} className="flex animate-fade-in justify-end">
              <div className="max-w-[85%] rounded-2xl rounded-br-md bg-brand-600 px-4 py-2.5 text-sm text-white shadow-sm">{m.message}</div>
            </div>
          ) : (
            <AssistantMessage
              key={m.message_id}
              m={m}
              trace={showTraces && m.trace_id ? traceById.get(m.trace_id) : undefined}
            />
          ),
        )}
        {sending && <Typing />}
      </div>

      {/* Respuestas sugeridas + input */}
      <div className="border-t border-zinc-100 bg-white p-3">
        {suggestions.length > 0 && (
          <div className="thin-scroll mb-2 flex gap-2 overflow-x-auto pb-1">
            {suggestions.map((s) => (
              <button
                key={s}
                onClick={() => send(s)}
                className="shrink-0 rounded-full bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-700 ring-1 ring-brand-200 transition hover:bg-brand-100"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <div className="flex items-end gap-2 rounded-2xl bg-zinc-100 p-1.5 ring-brand-500/30 transition focus-within:bg-white focus-within:ring-4">
          <textarea
            ref={input}
            rows={1}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKey}
            maxLength={1000}
            placeholder="Escribí o tocá el micrófono…"
            className="max-h-32 min-h-10 flex-1 resize-none bg-transparent px-3 py-2.5 text-sm outline-none placeholder:text-zinc-400"
          />
          <MicButton onText={send} className="relative h-10 min-w-10" />
          <button
            onClick={() => send(text)}
            disabled={!text.trim() || sending}
            className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white transition hover:bg-brand-700 disabled:bg-zinc-300"
            aria-label="Enviar"
          >
            <SendHorizontal size={18} />
          </button>
        </div>
        <p className="mt-1.5 text-center text-[10px] text-zinc-400">
          Nova usa IA y puede equivocarse. Precio y stock se muestran siempre desde nuestro sistema.
        </p>
      </div>
    </aside>
  )
}

function Welcome({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="animate-fade-in px-2 pt-6 text-center">
      <div className="mx-auto mb-4 flex size-16 items-center justify-center rounded-3xl bg-linear-to-br from-brand-500 to-mint-500 text-white shadow-lg shadow-brand-500/30">
        <Sparkles size={30} />
      </div>
      <h3 className="text-xl font-bold">¡Hola! Soy Nova 👋</h3>
      <p className="mx-auto mt-1 max-w-xs text-sm text-zinc-500">
        Contame qué necesitás, para qué lo vas a usar y tu presupuesto. Te recomiendo, comparo opciones y te ayudo a comprar.
      </p>
      <div className="mt-6 space-y-2 text-left">
        {STARTERS.map((s) => (
          <button
            key={s}
            onClick={() => onPick(s)}
            className="group flex w-full items-center gap-3 rounded-xl bg-white px-4 py-3 text-sm ring-1 ring-zinc-200 transition hover:ring-brand-300"
          >
            <span className="flex-1">{s}</span>
            <ArrowRight size={16} className="text-zinc-300 transition group-hover:translate-x-0.5 group-hover:text-brand-500" />
          </button>
        ))}
      </div>
      <p className="mt-4 text-xs text-zinc-400">También podés hablarme con el micrófono 🎙️</p>
    </div>
  )
}

function Typing() {
  return (
    <div className="flex animate-fade-in items-center gap-2 text-sm text-zinc-500">
      <div className="flex gap-1 rounded-2xl rounded-bl-md bg-white px-4 py-3 shadow-sm ring-1 ring-zinc-200/70">
        <span className="typing-dot size-1.5 rounded-full bg-brand-400" />
        <span className="typing-dot size-1.5 rounded-full bg-brand-400" />
        <span className="typing-dot size-1.5 rounded-full bg-brand-400" />
      </div>
      Nova está revisando el catálogo…
    </div>
  )
}

function AssistantMessage({ m, trace }: { m: ChatMessage; trace?: Trace }) {
  const navigate = useNavigate()
  const { setAssistantOpen } = useUI()
  return (
    <div className="flex animate-fade-in flex-col items-start gap-2">
      <div
        className={`max-w-[92%] rounded-2xl rounded-bl-md px-4 py-2.5 text-sm shadow-sm ring-1 ${
          m.is_error ? 'bg-rose-50 text-rose-800 ring-rose-200' : 'bg-white text-zinc-700 ring-zinc-200/70'
        }`}
      >
        <Markdown text={m.message} />
      </div>

      {m.display === 'comparison' && m.comparison ? (
        <div className="w-full space-y-2">
          <ComparisonTable data={m.comparison} compact />
          <Link
            to={`/comparar?ids=${m.comparison.products.map((p) => p.product_id).join(',')}`}
            onClick={() => isMobile() && setAssistantOpen(false)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:text-brand-800"
          >
            Ver comparación completa <ArrowRight size={13} />
          </Link>
        </div>
      ) : (
        m.products.length > 0 && (
          <div className="w-full space-y-2">
            {m.products.map((p, i) => (
              <MiniProductCard key={p.product_id} p={p} index={m.products.length > 1 ? i + 1 : undefined} />
            ))}
          </div>
        )
      )}

      {m.suggest_checkout && (
        <button
          onClick={() => {
            navigate('/checkout')
            if (isMobile()) setAssistantOpen(false)
          }}
          className="inline-flex items-center gap-2 rounded-xl bg-ink px-4 py-2 text-sm font-semibold text-white transition hover:bg-zinc-800"
        >
          Ir al checkout <ArrowRight size={15} />
        </button>
      )}
      {trace && <div className="w-full"><TraceView trace={trace} /></div>}
    </div>
  )
}

function MiniProductCard({ p, index }: { p: ProductSummary; index?: number }) {
  const { add } = useCart()
  const { setAssistantOpen } = useUI()
  const unavailable = p.available_qty === 0
  return (
    <div className="flex gap-3 rounded-2xl bg-white p-2.5 ring-1 ring-zinc-200/80 transition hover:ring-brand-200">
      <Link
        to={`/producto/${p.product_id}`}
        onClick={() => isMobile() && setAssistantOpen(false)}
        className="relative shrink-0"
      >
        <ProductImage category={p.category} className="size-[72px] rounded-xl" iconSize={28} dimmed={unavailable} />
        {index && (
          <span className="absolute -left-1.5 -top-1.5 flex size-5 items-center justify-center rounded-full bg-ink text-[10px] font-bold text-white">
            {index}
          </span>
        )}
      </Link>
      <div className="flex min-w-0 flex-1 flex-col">
        <Link
          to={`/producto/${p.product_id}`}
          onClick={() => isMobile() && setAssistantOpen(false)}
          className="truncate text-sm font-semibold hover:text-brand-700"
        >
          {p.name}
        </Link>
        <div className="flex items-center gap-2 text-xs text-zinc-500">
          <span className="truncate">{p.brand}</span>
          <Rating value={p.rating} />
        </div>
        <div className="mt-auto flex items-center justify-between gap-2 pt-1">
          <div className="leading-tight">
            <span className="font-bold">{money(p.price)}</span>
            {p.discount_percent > 0 && (
              <span className="ml-1.5 text-[10px] font-bold text-emerald-700">-{Math.round(p.discount_percent)}%</span>
            )}
            <div>
              <StockBadge status={p.stock_status} qty={p.available_qty} />
            </div>
          </div>
          <button
            disabled={unavailable || add.isPending}
            onClick={() => add.mutate({ productId: p.product_id, name: p.name })}
            className="flex items-center gap-1 rounded-lg bg-zinc-900 px-2.5 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-600 disabled:bg-zinc-200 disabled:text-zinc-500"
          >
            <Plus size={14} />
            {unavailable ? 'Sin stock' : 'Agregar'}
          </button>
        </div>
      </div>
    </div>
  )
}
