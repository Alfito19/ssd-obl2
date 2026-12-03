import { LoaderCircle, Mic, Square } from 'lucide-react'
import { useUI } from '../context/ui'
import { useVoiceRecorder } from '../hooks/useVoiceRecorder'

/** Botón de voz: click para grabar, click para terminar. El texto transcripto se entrega
 *  a `onText` (normalmente: se envía al asistente como una consulta escrita). */
export function MicButton({ onText, className = '' }: { onText: (text: string) => void; className?: string }) {
  const { toast } = useUI()
  const { state, seconds, toggle } = useVoiceRecorder(onText, (message) => toast({ kind: 'error', message }))

  const label =
    state === 'recording' ? 'Terminar y enviar' : state === 'transcribing' ? 'Transcribiendo…' : 'Consultar por voz'

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={state === 'transcribing'}
      title={label}
      aria-label={label}
      className={`flex shrink-0 items-center justify-center gap-1.5 rounded-full transition ${
        state === 'recording'
          ? 'bg-rose-500 px-3 text-white shadow-lg shadow-rose-500/30'
          : 'text-zinc-500 hover:bg-brand-50 hover:text-brand-600'
      } ${className}`}
    >
      {state === 'recording' && <span className="absolute inset-0 animate-ping rounded-full bg-rose-400/40" />}
      {state === 'transcribing' ? (
        <LoaderCircle size={18} className="animate-spin" />
      ) : state === 'recording' ? (
        <>
          <Square size={12} className="relative fill-white" />
          <span className="relative text-xs font-semibold tabular-nums">0:{String(seconds).padStart(2, '0')}</span>
        </>
      ) : (
        <Mic size={18} />
      )}
    </button>
  )
}
