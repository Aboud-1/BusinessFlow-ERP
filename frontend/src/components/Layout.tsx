import { useSyncExternalStore } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { getBaseCurrency, subscribeCurrency } from '../lib/api'
import {
  Activity,
  BarChart3,
  Boxes,
  BookOpen,
  CalendarDays,
  CreditCard,
  ClipboardList,
  LayoutDashboard,
  Languages,
  LogOut,
  Menu,
  Package,
  Receipt,
  Scale,
  Settings,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Truck,
  Undo2,
  UserCog,
  Users,
  Warehouse,
  X,
  Coins,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { useAuth } from '../lib/auth'
import { useI18n } from '../lib/i18n'

type NavItem = { to: string; key: string; icon: typeof LayoutDashboard; perm: string }
type NavGroup = { key: string; items: NavItem[] }

const groups: NavGroup[] = [
  { key: 'overview', items: [{ to: '/', key: 'dashboard', icon: LayoutDashboard, perm: 'dashboard.read' }] },
  {
    key: 'operations',
    items: [
      { to: '/products', key: 'products', icon: Package, perm: 'products.read' },
      { to: '/warehouses', key: 'warehouses', icon: Warehouse, perm: 'warehouses.read' },
      { to: '/inventory', key: 'inventory', icon: Boxes, perm: 'inventory.read' },
      { to: '/customers', key: 'customers', icon: Users, perm: 'customers.read' },
      { to: '/suppliers', key: 'suppliers', icon: Truck, perm: 'suppliers.read' },
      { to: '/sales', key: 'sales', icon: ShoppingCart, perm: 'sales.read' },
      { to: '/purchases', key: 'purchases', icon: ShoppingBag, perm: 'purchases.read' },
      { to: '/purchase-register', key: 'nav_purchase_register', icon: ClipboardList, perm: 'purchases.read' },
      { to: '/returns', key: 'returns', icon: Undo2, perm: 'returns.read' },
      { to: '/payments', key: 'payments', icon: CreditCard, perm: 'payments.read' },
      { to: '/expenses', key: 'expenses', icon: Receipt, perm: 'expenses.read' },
      { to: '/income', key: 'income', icon: Coins, perm: 'income.read' },
    ],
  },
  {
    key: 'finance',
    items: [
      { to: '/accounting', key: 'accounting', icon: BookOpen, perm: 'accounting.read' },
      { to: '/reports', key: 'reports', icon: BarChart3, perm: 'reports.read' },
      { to: '/reconciliation', key: 'reconciliation', icon: Scale, perm: 'reconciliation.read' },
    ],
  },
  {
    key: 'admin',
    items: [
      { to: '/users', key: 'users', icon: UserCog, perm: 'users.read' },
      { to: '/audit', key: 'audit', icon: ShieldCheck, perm: 'audit.read' },
      { to: '/settings', key: 'settings', icon: Settings, perm: 'settings.read' },
    ],
  },
]

function initials(name?: string, email?: string) {
  const source = (name || email || 'BF').trim()
  const parts = source.includes('@') ? [source.split('@')[0]] : source.split(/\s+/)
  return parts.slice(0, 2).map((part) => part.charAt(0)).join('').toUpperCase()
}

export default function Layout() {
  const { user, logout, hasPerm } = useAuth()
  const { t, lang, setLang, dir } = useI18n()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)

  const currentItem = useMemo(
    () => groups.flatMap((group) => group.items).find((item) =>
      item.to === '/' ? location.pathname === '/' : location.pathname.startsWith(item.to),
    ),
    [location.pathname],
  )
  const displayDate = new Intl.DateTimeFormat(lang === 'ar' ? 'ar-YE' : 'en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  }).format(new Date())

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div dir={dir} className="min-h-screen bg-[#f4f7f8] text-slate-900 lg:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-[70] focus:rounded-xl focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-emerald-800 focus:shadow-lg focus:ring-2 focus:ring-emerald-400">{t('skipToContent')}</a>
      {mobileOpen && (
        <button
          type="button"
          aria-label={t('closeNavigation')}
          className="fixed inset-0 z-30 cursor-default bg-slate-950/50 backdrop-blur-[2px] lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        style={{ insetInlineStart: 0 }}
        className={`print:hidden fixed inset-y-0 z-40 flex w-[280px] flex-col overflow-hidden bg-[#102521] text-white shadow-2xl shadow-slate-950/10 transition-transform duration-300 lg:sticky lg:top-0 lg:h-screen lg:shrink-0 lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : dir === 'rtl' ? 'translate-x-full' : '-translate-x-full'
        }`}
      >
        <div className="relative flex h-[82px] shrink-0 items-center gap-3 border-b border-white/[0.08] px-5">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-400 text-lg font-black text-[#102521] shadow-lg shadow-emerald-950/20">
            B<span className="text-emerald-800">.</span>
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-[17px] font-bold tracking-tight">BusinessFlow</div>
            <div className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.19em] text-emerald-100/55">ERP · v2.3</div>
          </div>
          <button
            type="button"
            aria-label={t('closeNavigation')}
            className="rounded-lg p-2 text-white/60 transition hover:bg-white/10 hover:text-white lg:hidden"
            onClick={() => setMobileOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <div className="flex min-h-0 flex-1 flex-col px-3 py-5">
          <div className="mb-3 flex items-center gap-2 px-3 text-[10px] font-semibold uppercase tracking-[0.2em] text-emerald-100/40">
            <Activity size={13} />
            <span>{t('workspace')}</span>
          </div>
          <nav aria-label={t('primaryNavigation')} className="min-h-0 flex-1 space-y-5 overflow-y-auto pb-4">
            {groups.map((group) => {
              const items = group.items.filter((item) => hasPerm(item.perm))
              if (!items.length) return null
              return (
                <div key={group.key}>
                  <div className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-white/35">
                    {t(group.key)}
                  </div>
                  <div className="space-y-1">
                    {items.map((item) => {
                      const Icon = item.icon
                      return (
                        <NavLink
                          key={item.to}
                          to={item.to}
                          end={item.to === '/'}
                          onClick={() => setMobileOpen(false)}
                          className={({ isActive }) =>
                            `group relative flex min-h-10 items-center gap-3 rounded-xl px-3 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 ${
                              isActive
                                ? 'bg-emerald-300/[0.14] text-emerald-200 shadow-sm ring-1 ring-inset ring-emerald-200/[0.08]'
                                : 'text-slate-300/80 hover:bg-white/[0.06] hover:text-white'
                            }`
                          }
                        >
                          {({ isActive }) => (
                            <>
                              <Icon size={17} strokeWidth={isActive ? 2.2 : 1.8} className="shrink-0" />
                              <span className="min-w-0 flex-1 truncate">{t(item.key)}</span>
                              {isActive && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-300 shadow-[0_0_10px_rgba(110,231,183,.85)]" />}
                            </>
                          )}
                        </NavLink>
                      )
                    })}
                  </div>
                </div>
              )
            })}
          </nav>

          <div className="mt-3 rounded-2xl border border-white/[0.08] bg-white/[0.045] p-3.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-white/80">
              <span className="h-2 w-2 rounded-full bg-emerald-300" />
              {t('businessWorkspace')}
            </div>
            <p className="mt-1.5 text-[11px] leading-5 text-white/45">{t('workspaceCaption')}</p>
          </div>
        </div>

        <div className="shrink-0 border-t border-white/[0.08] px-4 py-3 text-[10px] text-white/35">
          {t('allRightsReserved')} · BusinessFlow ERP
        </div>
      </aside>

      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <header className="print:hidden sticky top-0 z-20 flex h-[72px] shrink-0 items-center justify-between gap-3 border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-xl sm:px-6 xl:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              aria-label={t('openNavigation')}
              aria-expanded={mobileOpen}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 lg:hidden"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={19} />
            </button>
            <div className="min-w-0">
              <p className="hidden text-[10px] font-semibold uppercase tracking-[0.17em] text-slate-400 sm:block">{user?.company?.name || t('businessWorkspace')}</p>
              <div className="truncate text-[15px] font-semibold tracking-tight text-slate-900 sm:mt-0.5 sm:text-base">
                {currentItem ? t(currentItem.key) : t('dashboard')}
              </div>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <div className="hidden items-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 text-xs font-medium text-slate-500 md:flex">
              <CalendarDays size={15} className="text-slate-400" />
              <span>{displayDate}</span>
            </div>
            <button
              type="button"
              onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')}
              className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 shadow-sm transition hover:border-emerald-200 hover:bg-emerald-50 hover:text-emerald-800"
              aria-label={t('switchLanguage')}
              title={t('switchLanguage')}
            >
              <Languages size={15} />
              <span>{lang === 'ar' ? 'EN' : 'عربي'}</span>
            </button>
            <div className="hidden h-8 w-px bg-slate-200 sm:block" />
            <div className="flex items-center gap-2.5">
              <div className="hidden text-end sm:block">
                <div className="max-w-36 truncate text-[13px] font-semibold text-slate-800">{user?.name || user?.email}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">{user?.role ? t(user.role) : t('user')}</div>
              </div>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-100 text-xs font-bold text-emerald-800 ring-1 ring-inset ring-emerald-200/70" aria-hidden="true">
                {initials(user?.name, user?.email)}
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="flex h-10 w-10 items-center justify-center rounded-xl text-slate-500 transition hover:bg-rose-50 hover:text-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-300"
              title={t('logout')}
              aria-label={t('logout')}
            >
              <LogOut size={17} />
            </button>
          </div>
        </header>

        <main id="main" tabIndex={-1} className="outline-none mx-auto w-full max-w-[1720px] flex-1 p-4 sm:p-6 xl:p-8">
          <CurrencyBoundary />
        </main>
      </div>
    </div>
  )
}

/** Remounts the page tree when the company currency changes, so every figure on screen is re-formatted immediately. */
function CurrencyBoundary() {
  const currency = useSyncExternalStore(subscribeCurrency, getBaseCurrency)
  return <div key={currency}><Outlet /></div>
}
