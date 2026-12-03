import {
  Cable,
  HardDrive,
  Headphones,
  Keyboard,
  Laptop,
  Monitor,
  Mouse,
  Package,
  Printer,
  Router,
  Speaker,
  Tablet,
  Webcam,
  type LucideIcon,
} from 'lucide-react'

// El dataset trae imágenes placeholder genéricas (placehold.co con el SKU). En su lugar
// mostramos una ilustración consistente por categoría: se ve prolijo y no inventa fotos.
const STYLE: Record<string, { icon: LucideIcon; from: string; to: string; fg: string }> = {
  Monitors: { icon: Monitor, from: '#ede9fe', to: '#ddd6fe', fg: '#5b21b6' },
  Laptops: { icon: Laptop, from: '#e0f2fe', to: '#bae6fd', fg: '#075985' },
  Headphones: { icon: Headphones, from: '#fce7f3', to: '#fbcfe8', fg: '#9d174d' },
  Keyboards: { icon: Keyboard, from: '#fef3c7', to: '#fde68a', fg: '#92400e' },
  Mice: { icon: Mouse, from: '#dcfce7', to: '#bbf7d0', fg: '#166534' },
  Webcams: { icon: Webcam, from: '#ffe4e6', to: '#fecdd3', fg: '#9f1239' },
  'Docking Stations': { icon: Cable, from: '#e0e7ff', to: '#c7d2fe', fg: '#3730a3' },
  'External Storage': { icon: HardDrive, from: '#f1f5f9', to: '#e2e8f0', fg: '#334155' },
  Routers: { icon: Router, from: '#ccfbf1', to: '#99f6e4', fg: '#115e59' },
  Speakers: { icon: Speaker, from: '#ffedd5', to: '#fed7aa', fg: '#9a3412' },
  Printers: { icon: Printer, from: '#f5f5f4', to: '#e7e5e4', fg: '#44403c' },
  Tablets: { icon: Tablet, from: '#fae8ff', to: '#f5d0fe', fg: '#86198f' },
}

interface Props {
  category: string
  brand?: string
  className?: string
  iconSize?: number
  dimmed?: boolean
}

export function ProductImage({ category, brand, className = '', iconSize = 56, dimmed }: Props) {
  const s = STYLE[category] ?? { icon: Package, from: '#f4f4f5', to: '#e4e4e7', fg: '#3f3f46' }
  const Icon = s.icon
  return (
    <div
      className={`relative flex items-center justify-center overflow-hidden ${dimmed ? 'opacity-50 grayscale' : ''} ${className}`}
      style={{ background: `linear-gradient(135deg, ${s.from}, ${s.to})` }}
    >
      <div className="absolute -right-6 -bottom-6 size-24 rounded-full bg-white/30" />
      <div className="absolute -left-4 -top-4 size-16 rounded-full bg-white/20" />
      <Icon size={iconSize} strokeWidth={1.4} color={s.fg} className="relative drop-shadow-sm" />
      {brand && (
        <span
          className="absolute bottom-2 left-2.5 text-[10px] font-bold uppercase tracking-widest opacity-60"
          style={{ color: s.fg }}
        >
          {brand}
        </span>
      )}
    </div>
  )
}
