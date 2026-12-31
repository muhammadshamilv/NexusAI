import { Navigate, Outlet, useLocation } from 'react-router'
import { useMe } from '../accounts/config/hooks.ts'

export function RequireSignIn() {
  const me = useMe()
  const location = useLocation()

  if (me.isPending) return <p className="p-8 text-muted">Loading…</p>
  if (me.isError) {
    return <p className="p-8 text-red-300">Cannot reach the server. Check that it is running, then reload.</p>
  }
  if (!me.data) return <Navigate to="/sign-in" replace state={{ from: location.pathname }} />
  return <Outlet />
}
