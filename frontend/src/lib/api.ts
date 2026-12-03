import type {
  Cart,
  Category,
  ChatMessage,
  CheckoutRequest,
  CheckoutSummary,
  Comparison,
  DeliveryMethod,
  Order,
  ProductDetail,
  ProductPage,
  SearchResult,
  Trace,
  Transcription,
  Warehouse,
} from './types'

// Sesión anónima: un UUID por navegador. Reemplaza al login (fuera de alcance).
function sessionId(): string {
  const KEY = 'mercanova.session'
  let id = localStorage.getItem(KEY)
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem(KEY, id)
  }
  return id
}

/** Error con el mensaje "para humanos" que devuelve el backend ({error, message, details}). */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('X-Session-Id', sessionId())
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`/api${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, 'network', 'No pudimos conectarnos con el servidor. Revisá tu conexión.')
  }
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(
      response.status,
      body?.error ?? 'unknown',
      body?.message ?? 'Ocurrió un error inesperado.',
      body?.details ?? {},
    )
  }
  return body as T
}

const qs = (params: Record<string, string | number | boolean | undefined | null>) => {
  const search = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') search.set(k, String(v))
  const s = search.toString()
  return s ? `?${s}` : ''
}

export interface ProductQuery {
  q?: string
  category?: string
  brand?: string
  min_price?: number
  max_price?: number
  in_stock?: boolean
  sort?: string
  page?: number
  page_size?: number
}

export const api = {
  products: (params: ProductQuery) => request<ProductPage>(`/products${qs({ ...params })}`),
  product: (id: string) => request<ProductDetail>(`/products/${encodeURIComponent(id)}`),
  search: (params: { q: string; category?: string; max_price?: number; in_stock?: boolean; limit?: number }) =>
    request<SearchResult>(`/search${qs(params)}`),
  compare: (ids: string[]) => request<Comparison>(`/products/compare${qs({ ids: ids.join(',') })}`),
  categories: () => request<Category[]>('/categories'),
  warehouses: () => request<Warehouse[]>('/warehouses'),

  cart: () => request<Cart>('/cart'),
  addToCart: (product_id: string, quantity = 1) =>
    request<Cart>('/cart/items', { method: 'POST', body: JSON.stringify({ product_id, quantity }) }),
  setCartQty: (product_id: string, quantity: number) =>
    request<Cart>(`/cart/items/${encodeURIComponent(product_id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    }),
  removeFromCart: (product_id: string) =>
    request<Cart>(`/cart/items/${encodeURIComponent(product_id)}`, { method: 'DELETE' }),

  checkoutSummary: (delivery_method: DeliveryMethod, pickup_warehouse_id?: string) =>
    request<CheckoutSummary>(`/checkout/summary${qs({ delivery_method, pickup_warehouse_id })}`),
  placeOrder: (body: CheckoutRequest, idempotencyKey: string) =>
    request<Order>('/orders', {
      method: 'POST',
      body: JSON.stringify(body),
      headers: { 'Idempotency-Key': idempotencyKey },
    }),
  orders: () => request<Order[]>('/orders'),
  order: (number: string) => request<Order>(`/orders/${encodeURIComponent(number)}`),

  chat: (message: string) => request<ChatMessage>('/chat', { method: 'POST', body: JSON.stringify({ message }) }),
  chatHistory: () => request<ChatMessage[]>('/chat/history'),
  clearChat: () => request<void>('/chat/history', { method: 'DELETE' }),
  traces: (limit = 30) => request<Trace[]>(`/chat/traces${qs({ limit })}`),

  transcribe: (audio: Blob) => {
    const form = new FormData()
    const ext = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'mp4' : 'webm'
    form.append('audio', audio, `consulta.${ext}`)
    return request<Transcription>('/voice/transcribe', { method: 'POST', body: form })
  },
}
