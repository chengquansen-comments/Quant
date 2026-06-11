import { NavLink } from 'react-router-dom'

const items = [
  { to: '/research/hkipo', label: '打新预测', end: true },
  { to: '/research/hkipo/models', label: '模型组件', end: true },
  { to: '/research/hkipo/live', label: '未上市推演', end: true },
]

export function HKIPONavTabs() {
  return (
    <div className="flex gap-2 overflow-x-auto border-b border-white/6 pb-3" aria-label="港股打新研究导航">
      {items.map((item) => (
        <NavLink
          className={({ isActive }) =>
            [
              'qs-control shrink-0 px-4 py-2 text-sm font-medium',
              isActive ? 'qs-control-active' : '',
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
