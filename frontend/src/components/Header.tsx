import { useQuery } from '@tanstack/react-query'
import { Package, Search, ShoppingBag, Sparkles } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, NavLink, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useChat } from '../context/chat'
import { useUI } from '../context/ui'
import { useCart } from '../hooks/useCart'
import { api } from '../lib/api'
import { categoryEs } from '../lib/format'
import { MicButton } from './MicButton'

export function Logo() {
  return (
    <Link to="/" className="flex shrink-0 items-center gap-2">
      <img src="/favicon.svg" alt="" className="size-8" />
      <span className="text-lg font-extrabold tracking-tight">
        Merca<span className="text-brand-600">Nova</span>
      </span>
    </Link>
  )
}

export function Header() {
  const navigate = useNavigate()
  const location = useLocation()
  const [params] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const { setCartOpen, assistantOpen, setAssistantOpen } = useUI()
  const { ask } = useChat()
  const { cart } = useCart()
  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: Infinity })

  useEffect(() => {
    if (location.pathname === '/buscar') setQ(params.get('q') ?? '')
  }, [location.pathname, params])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (q.trim().length >= 2) navigate(`/buscar?q=${encodeURIComponent(q.trim())}`)
  }

  const count = cart?.item_count ?? 0
  const activeCategory = params.get('category')

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200/80 bg-white/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3 sm:gap-6">
        <Logo />

        <form onSubmit={submit} className="relative hidden flex-1 md:block">
          <Search size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-zinc-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Buscá lo que necesitás: “auriculares para videollamadas”…"
            className="h-11 w-full rounded-full bg-zinc-100 pl-11 pr-14 text-sm outline-none ring-brand-500/30 transition placeholder:text-zinc-400 focus:bg-white focus:ring-4"
          />
          <MicButton onText={ask} className="absolute right-1.5 top-1/2 h-8 min-w-8 -translate-y-1/2" />
        </form>

        <nav className="ml-auto flex items-center gap-1 sm:gap-2">
          <button
            onClick={() => setAssistantOpen(!assistantOpen)}
            className={`flex items-center gap-2 rounded-full px-3 py-2 text-sm font-semibold transition sm:px-4 ${
              assistantOpen
                ? 'bg-brand-600 text-white'
                : 'bg-linear-to-r from-brand-500 to-brand-700 text-white shadow-md shadow-brand-500/30 hover:brightness-110'
            }`}
          >
            <Sparkles size={16} />
            <span className="hidden sm:inline">Preguntale a Nova</span>
          </button>
          <NavLink
            to="/ordenes"
            className={({ isActive }) =>
              `flex items-center gap-2 rounded-full px-3 py-2 text-sm font-medium transition hover:bg-zinc-100 ${isActive ? 'text-brand-700' : 'text-zinc-600'}`
            }
          >
            <Package size={18} />
            <span className="hidden lg:inline">Mis compras</span>
          </NavLink>
          <button
            onClick={() => setCartOpen(true)}
            className="relative flex items-center gap-2 rounded-full px-3 py-2 text-sm font-medium text-zinc-600 transition hover:bg-zinc-100"
            aria-label="Carrito"
          >
            <ShoppingBag size={19} />
            <span className="hidden lg:inline">Carrito</span>
            {count > 0 && (
              <span key={count} className="absolute -right-0.5 -top-0.5 flex size-5 animate-pop items-center justify-center rounded-full bg-brand-600 text-[11px] font-bold text-white lg:static lg:size-5">
                {count}
              </span>
            )}
          </button>
        </nav>
      </div>

      <div className="mx-auto max-w-7xl overflow-x-auto px-4 thin-scroll">
        <div className="flex gap-1 pb-2 text-sm">
          <CategoryLink to="/productos" active={location.pathname === '/productos' && !activeCategory}>
            Todo
          </CategoryLink>
          {categories.data?.map((c) => (
            <CategoryLink
              key={c.category}
              to={`/productos?category=${encodeURIComponent(c.category)}`}
              active={activeCategory === c.category}
            >
              {categoryEs(c.category)}
            </CategoryLink>
          ))}
        </div>
      </div>
    </header>
  )
}

function CategoryLink({ to, active, children }: { to: string; active: boolean; children: string }) {
  return (
    <Link
      to={to}
      className={`shrink-0 rounded-full px-3 py-1.5 font-medium transition ${
        active ? 'bg-ink text-white' : 'text-zinc-600 hover:bg-zinc-100 hover:text-ink'
      }`}
    >
      {children}
    </Link>
  )
}
