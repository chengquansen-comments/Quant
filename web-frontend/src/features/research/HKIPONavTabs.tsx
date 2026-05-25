import { NavLink } from 'react-router-dom'

const items = [
  { to: '/research/hkipo', label: '港股打新', end: true },
  { to: '/research/hkipo/models', label: '打新模型', end: true },
  { to: '/research/hkipo/live', label: '未上市打新', end: true },
]

export function HKIPONavTabs() {
  return (
    <div className="flex gap-2 overflow-x-auto border-b border-white/6 pb-3" aria-label="HKIPO research navigation">
      {items.map((item) => (
        <NavLink
          className={({ isActive }) =>
            [
              'shrink-0 rounded-lg border px-4 py-2 text-sm font-medium transition',
              isActive
                ? 'border-[#2dd4bf]/40 bg-[#2dd4bf]/10 text-[#2dd4bf]'
                : 'border-white/8 bg-white/[0.02] text-slate-300 hover:border-white/16 hover:bg-white/[0.04]',
            ].join(' ')
          }
          end={item.end}
          key={item.to}
          to={item.to}
        >
          {item.label}
        </NavLink>
      ))}
    </div>
  )
}
