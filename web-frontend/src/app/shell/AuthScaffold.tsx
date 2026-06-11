import { Outlet } from 'react-router-dom'

import { AppBackground } from './AppBackground'

export function AuthScaffold() {
  return (
    <div className="relative min-h-[100dvh] overflow-hidden">
      <AppBackground />
      <div className="relative z-10 flex min-h-[100dvh] items-center justify-center px-6 py-10">
        <Outlet />
      </div>
    </div>
  )
}
