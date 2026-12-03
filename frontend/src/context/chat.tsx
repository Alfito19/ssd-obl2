import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react'
import { api, ApiError } from '../lib/api'
import type { ChatMessage } from '../lib/types'
import { useUI } from './ui'

interface ChatState {
  messages: ChatMessage[]
  loadingHistory: boolean
  sending: boolean
  /** Abre el panel del asistente y envía el mensaje (desde cualquier parte de la app). */
  ask: (text: string) => void
  reset: () => Promise<void>
}

const ChatContext = createContext<ChatState | null>(null)

function userBubble(text: string): ChatMessage {
  return {
    message_id: -Date.now(),
    role: 'user',
    message: text,
    display: 'none',
    products: [],
    comparison: null,
    needs_clarification: false,
    suggested_replies: [],
    suggest_checkout: false,
    cart: null,
    cart_changed: false,
    is_error: false,
    trace_id: null,
    created_at: new Date().toISOString(),
  }
}

export function ChatProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const { setAssistantOpen, toast } = useUI()
  const history = useQuery({ queryKey: ['chat'], queryFn: api.chatHistory })

  const send = useMutation({
    mutationFn: (text: string) => api.chat(text),
    onMutate: (text) => {
      // Optimista: el mensaje del usuario aparece al instante
      qc.setQueryData<ChatMessage[]>(['chat'], (old = []) => [...old, userBubble(text)])
    },
    onSuccess: (reply) => {
      qc.setQueryData<ChatMessage[]>(['chat'], (old = []) => [...old, reply])
      // El agente pudo modificar el carrito: sincronizamos sin pedirlo de nuevo
      if (reply.cart) qc.setQueryData(['cart'], reply.cart)
      if (reply.cart_changed) toast({ kind: 'success', message: 'Nova actualizó tu carrito' })
      qc.invalidateQueries({ queryKey: ['traces'] })
    },
    onError: (err) => {
      const message = err instanceof ApiError ? err.message : 'No pudimos enviar el mensaje.'
      qc.setQueryData<ChatMessage[]>(['chat'], (old = []) => [
        ...old,
        { ...userBubble(message), message_id: -Date.now() - 1, role: 'assistant', is_error: true },
      ])
    },
  })

  const ask = useCallback(
    (text: string) => {
      const clean = text.trim()
      if (!clean || send.isPending) return
      setAssistantOpen(true)
      send.mutate(clean)
    },
    [send, setAssistantOpen],
  )

  const reset = useCallback(async () => {
    await api.clearChat()
    qc.setQueryData(['chat'], [])
  }, [qc])

  const value = useMemo(
    () => ({
      messages: history.data ?? [],
      loadingHistory: history.isLoading,
      sending: send.isPending,
      ask,
      reset,
    }),
    [history.data, history.isLoading, send.isPending, ask, reset],
  )
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}

export function useChat() {
  const ctx = useContext(ChatContext)
  if (!ctx) throw new Error('useChat fuera de ChatProvider')
  return ctx
}
