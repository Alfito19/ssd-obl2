// Tipos que reflejan los schemas Pydantic del backend (app/schemas.py)

export interface ProductSummary {
  product_id: string
  sku: string
  name: string
  brand: string
  category: string
  subcategory: string
  short_description: string
  price: number
  list_price: number
  discount_percent: number
  currency: string
  rating: number | null
  review_count: number | null
  available_qty: number
  stock_status: 'In stock' | 'Low stock' | 'Out of stock' | 'Discontinued'
  image_url: string | null
  active: boolean
}

export interface ProductDetail extends ProductSummary {
  description: string
  recommended_for: string[]
  not_recommended_for: string[]
  key_features: string[]
  tags: string[]
  color: string | null
  warranty_months: number | null
  return_days: number | null
  weight_kg: number | null
  dimensions_cm: string | null
  launch_date: string | null
  specifications: { group: string; name: string; value: string }[]
  stock_by_warehouse: {
    warehouse_id: string
    name: string
    city: string
    available_qty: number
    pickup_enabled: boolean
  }[]
  related: { relation_type: RelationType; product: ProductSummary }[]
}

export type RelationType = 'alternative_to' | 'accessory_for' | 'often_bought_with'

export interface ProductPage {
  items: ProductSummary[]
  total: number
  page: number
  page_size: number
}

export interface SearchResult {
  query: string
  mode: 'hybrid' | 'keyword'
  items: { product: ProductSummary; score: number; similarity: number | null; matched_by: string[] }[]
}

export interface Category {
  category: string
  subcategories: string[]
  product_count: number
}

export interface Comparison {
  products: ProductSummary[]
  rows: { attribute: string; group: string; values: (string | null)[] }[]
}

export interface Warehouse {
  warehouse_id: string
  name: string
  city: string
  department: string
  pickup_enabled: boolean
}

export interface CartLine {
  product: ProductSummary
  quantity: number
  line_total: number
  issue: string | null
}

export interface Cart {
  items: CartLine[]
  item_count: number
  subtotal: number
  currency: string
  has_issues: boolean
}

export type DeliveryMethod = 'shipping' | 'pickup'
export type PaymentMethod = 'simulated_card' | 'cash_on_delivery'

export interface CheckoutRequest {
  customer_name: string
  customer_email: string
  customer_phone?: string
  delivery_method: DeliveryMethod
  shipping_address?: string
  shipping_city?: string
  pickup_warehouse_id?: string
  payment_method: PaymentMethod
}

export interface CheckoutSummary {
  cart: Cart
  delivery_method: DeliveryMethod
  shipping_cost: number
  total: number
  currency: string
  can_checkout: boolean
  issues: string[]
}

export interface Order {
  order_number: string
  status: string
  created_at: string
  customer_name: string
  customer_email: string
  delivery_method: DeliveryMethod
  shipping_address: string | null
  shipping_city: string | null
  pickup_warehouse: string | null
  payment_method: PaymentMethod
  items: {
    product_id: string
    product_name: string
    unit_price: number
    quantity: number
    line_total: number
    image_url: string | null
    category: string | null
  }[]
  subtotal: number
  shipping_cost: number
  total: number
  currency: string
}

export interface ChatMessage {
  message_id: number
  role: 'user' | 'assistant'
  message: string
  display: 'none' | 'products' | 'comparison'
  products: ProductSummary[]
  comparison: Comparison | null
  needs_clarification: boolean
  suggested_replies: string[]
  suggest_checkout: boolean
  cart: Cart | null
  cart_changed: boolean
  is_error: boolean
  trace_id: number | null
  created_at: string | null
}

export interface TraceStep {
  type: 'llm' | 'tool' | 'guardrail' | 'error'
  name?: string
  args?: Record<string, unknown>
  result?: unknown
  ok?: boolean
  ms?: number
  permission?: string
  [key: string]: unknown
}

export interface Trace {
  id: number
  user_message: string
  status: string
  steps: TraceStep[]
  llm_calls: number
  input_tokens: number
  output_tokens: number
  latency_ms: number
  created_at: string
}

export interface Transcription {
  text: string
  language: string
  duration_s: number
}
