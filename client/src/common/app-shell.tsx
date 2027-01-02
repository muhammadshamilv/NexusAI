import { LogOut } from 'lucide-react'
import { Link, Outlet, useNavigate } from 'react-router'
import { useMe, useSignOut } from '../accounts/config/hooks.ts'
import { can } from '../accounts/config/utils.ts'

export function AppShell() {
  const me = useMe()
  const signOut = useSignOut()
  const navigate = useNavigate()

  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-panel print:hidden">
        <div className="mx-auto flex max-w-screen-2xl items-center justify-between px-6 py-3">
          <Link to="/cases" className="text-lg font-semibold text-ink">
            NexusAI
          </Link>
          <div className="flex items-center gap-4 text-sm">
            {can(me.data?.permissions, 'users.manage') && (
              <Link to="/users" className="font-medium text-body hover:text-ink">
                Accounts
              </Link>
            )}
            {can(me.data?.permissions, 'models.manage') && (
              <Link to="/models" className="font-medium text-body hover:text-ink">
                Models
              </Link>
            )}
            <span className="text-right leading-tight">
              <span className="block font-medium text-ink">{me.data?.name}</span>
              <span className="block text-muted">{me.data?.role}</span>
            </span>
            <button
              type="button"
              onClick={() => signOut.mutate(undefined, { onSuccess: () => navigate('/sign-in') })}
              className="flex items-center gap-1.5 rounded-md border border-line-strong px-3 py-1.5 font-medium text-body hover:bg-raised"
            >
              <LogOut className="size-4" aria-hidden />
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-screen-2xl px-6 py-6">
        <Outlet />
      </main>
    </div>
  )
}
