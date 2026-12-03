import { CircleCheck, Info, TriangleAlert, X } from 'lucide-react'
import { useUI } from '../context/ui'

const ICON = {
  success: <CircleCheck size={18} className="text-emerald-400" />,
  error: <TriangleAlert size={18} className="text-rose-400" />,
  info: <Info size={18} className="text-sky-400" />,
}

export function Toaster() {
  const { toasts, dismissToast } = useUI()
  return (
    <div className="pointer-events-none fixed bottom-5 left-1/2 z-[60] flex w-full max-w-md -translate-x-1/2 flex-col gap-2 px-4">
      {toasts.map((t) => (
        <div
          key={t.id}
          role="status"
          className="pointer-events-auto flex animate-fade-in items-center gap-3 rounded-2xl bg-ink px-4 py-3 text-sm text-white shadow-2xl"
        >
          {ICON[t.kind]}
          <span className="flex-1">{t.message}</span>
          {t.action && (
            <button
              onClick={() => {
                t.action!.onClick()
                dismissToast(t.id)
              }}
              className="shrink-0 font-semibold text-brand-300 hover:text-brand-200"
            >
              {t.action.label}
            </button>
          )}
          <button onClick={() => dismissToast(t.id)} className="shrink-0 text-zinc-400 hover:text-white" aria-label="Cerrar">
            <X size={16} />
          </button>
        </div>
      ))}
    </div>
  )
}
