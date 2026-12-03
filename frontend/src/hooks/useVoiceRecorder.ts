import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../lib/api'

type State = 'idle' | 'recording' | 'transcribing'
const MAX_SECONDS = 30

/**
 * Graba audio con el micrófono (MediaRecorder), lo manda al backend para transcribir
 * (faster-whisper) y entrega el texto. Click para empezar, click para terminar.
 */
export function useVoiceRecorder(onText: (text: string) => void, onError: (message: string) => void) {
  const [state, setState] = useState<State>('idle')
  const [seconds, setSeconds] = useState(0)
  const recorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const timer = useRef<number | null>(null)

  const cleanup = () => {
    if (timer.current) window.clearInterval(timer.current)
    timer.current = null
    recorder.current?.stream.getTracks().forEach((t) => t.stop())
    recorder.current = null
  }
  useEffect(() => cleanup, [])

  const stop = useCallback(() => {
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }, [])

  const start = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      onError('Tu navegador no permite grabar audio.')
      return
    }
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      onError('Necesitamos permiso para usar el micrófono.')
      return
    }
    chunks.current = []
    const rec = new MediaRecorder(stream)
    recorder.current = rec
    rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data)
    rec.onstop = async () => {
      const blob = new Blob(chunks.current, { type: rec.mimeType || 'audio/webm' })
      cleanup()
      if (blob.size < 1000) {
        setState('idle')
        onError('La grabación fue muy corta. Probá hablar un poco más.')
        return
      }
      setState('transcribing')
      try {
        const { text } = await api.transcribe(blob)
        onText(text)
      } catch (err) {
        onError(err instanceof ApiError ? err.message : 'No pudimos procesar el audio.')
      } finally {
        setState('idle')
      }
    }
    rec.start()
    setSeconds(0)
    setState('recording')
    timer.current = window.setInterval(() => {
      setSeconds((s) => {
        if (s + 1 >= MAX_SECONDS) stop()
        return s + 1
      })
    }, 1000)
  }, [onError, onText, stop])

  const toggle = useCallback(() => {
    if (state === 'recording') stop()
    else if (state === 'idle') void start()
  }, [state, start, stop])

  return { state, seconds, toggle, maxSeconds: MAX_SECONDS }
}
