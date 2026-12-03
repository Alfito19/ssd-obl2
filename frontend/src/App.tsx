import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Compass } from 'lucide-react'
import { useEffect } from 'react'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router-dom'
import { AssistantPanel } from './components/AssistantPanel'
import { CartDrawer } from './components/CartDrawer'
import { CompareTray } from './components/CompareTray'
import { Header, Logo } from './components/Header'
import { Toaster } from './components/Toaster'
import { EmptyState } from './components/ui'
import { ChatProvider } from './context/chat'
import { CompareProvider } from './context/compare'
import { UIProvider, useUI } from './context/ui'
import { Catalog } from './pages/Catalog'
import { Checkout } from './pages/Checkout'
import { ComparePage } from './pages/ComparePage'
import { Home } from './pages/Home'
import { OrderPage, OrdersPage } from './pages/Orders'
import { ProductPage } from './pages/ProductPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, refetchOnWindowFocus: false, retry: 1 } },
})

function ScrollToTop() {
  const { pathname } = useLocation()
  // Con llaves: en Chrome reciente scrollTo() devuelve una Promise, y si el efecto la
  // devolviera React intentaría usarla como función de cleanup (y la app se rompe).
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])
  return null
}

function Layout() {
  const { assistantOpen } = useUI()
  return (
    // En desktop el panel del asistente empuja el contenido: se puede chatear y navegar a la vez
    <div className={`flex min-h-screen flex-col transition-[padding] duration-300 ${assistantOpen ? 'lg:pr-[440px]' : ''}`}>
      <Header />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/productos" element={<Catalog mode="browse" />} />
          <Route path="/buscar" element={<Catalog mode="search" />} />
          <Route path="/producto/:id" element={<ProductPage />} />
          <Route path="/comparar" element={<ComparePage />} />
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/orden/:number" element={<OrderPage />} />
          <Route path="/ordenes" element={<OrdersPage />} />
          <Route
            path="*"
            element={
              <EmptyState icon={<Compass size={28} />} title="Página no encontrada">
                <Link to="/" className="font-semibold text-brand-600">Volver al inicio</Link>
              </EmptyState>
            }
          />
        </Routes>
      </main>
      <footer className="mt-16 border-t border-zinc-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-6 text-xs text-zinc-500">
          <Logo />
          <span>Prototipo académico · Sistemas de Soporte de Decisión · ORT Uruguay · Compras simuladas</span>
        </div>
      </footer>
      <AssistantPanel />
      <CartDrawer />
      <CompareTray />
      <Toaster />
    </div>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ScrollToTop />
        <UIProvider>
          <CompareProvider>
            <ChatProvider>
              <Layout />
            </ChatProvider>
          </CompareProvider>
        </UIProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
