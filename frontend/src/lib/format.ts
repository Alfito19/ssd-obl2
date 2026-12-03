const usd = new Intl.NumberFormat('es-UY', { style: 'currency', currency: 'USD', currencyDisplay: 'code' })

/** "USD 1.299,90" */
export const money = (value: number) => usd.format(value).replace(/ /g, ' ')

export const dateTime = (iso: string) =>
  new Intl.DateTimeFormat('es-UY', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso))

// Traducciones de categorías y etiquetas del dataset (que está en inglés)
export const CATEGORY_ES: Record<string, string> = {
  Monitors: 'Monitores',
  Laptops: 'Notebooks',
  Headphones: 'Auriculares',
  Keyboards: 'Teclados',
  Mice: 'Mouse',
  Webcams: 'Webcams',
  'Docking Stations': 'Docks y hubs',
  'External Storage': 'Almacenamiento',
  Routers: 'Routers',
  Speakers: 'Parlantes',
  Printers: 'Impresoras',
  Tablets: 'Tablets',
}

export const categoryEs = (category: string) => CATEGORY_ES[category] ?? category

export const STOCK_LABEL: Record<string, string> = {
  'In stock': 'En stock',
  'Low stock': 'Últimas unidades',
  'Out of stock': 'Sin stock',
  Discontinued: 'Discontinuado',
}

export const RELATION_LABEL = {
  alternative_to: 'Alternativas similares',
  accessory_for: 'Accesorios recomendados',
  often_bought_with: 'Se compran juntos',
} as const

// Usos del dataset (recommended_for / not_recommended_for): conjunto chico y cerrado
const USE_ES: Record<string, string> = {
  'air travel': 'viajes en avión', backups: 'backups', calls: 'llamadas', commuting: 'traslados diarios',
  'competitive gaming': 'gaming competitivo', 'content creation': 'creación de contenido', 'creative work': 'trabajo creativo',
  'desk audio': 'audio de escritorio', 'desk setup': 'armar el escritorio', documents: 'documentos', ergonomics: 'ergonomía',
  gaming: 'gaming', 'high-end gaming': 'gaming exigente', 'home networking': 'red hogareña', 'home office': 'home office',
  'hybrid work': 'trabajo híbrido', 'laptop expansion': 'expandir la notebook', 'large homes': 'casas grandes', media: 'multimedia',
  movies: 'películas', multitasking: 'multitarea', music: 'música', 'note taking': 'tomar notas', 'office work': 'trabajo de oficina',
  'photo printing': 'imprimir fotos', photos: 'fotos', 'portable storage': 'almacenamiento portátil', productivity: 'productividad',
  programming: 'programación', 'remote work': 'trabajo remoto', 'shared quiet spaces': 'espacios compartidos silenciosos',
  'small business': 'pequeñas empresas', sports: 'deporte', streaming: 'streaming', study: 'estudio', travel: 'viajes',
  typing: 'escribir mucho', 'video calls': 'videollamadas', 'video editing': 'edición de video',
}
export const useEs = (use: string) => {
  const es = USE_ES[use.toLowerCase()] ?? use
  return es.charAt(0).toUpperCase() + es.slice(1)
}

export const pluralize =(n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
