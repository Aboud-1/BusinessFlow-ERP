import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ArrowDownToLine, ArrowUpFromLine, BookOpenText, CalendarRange, CircleDollarSign, PackageCheck, ShoppingCart, Users, Wallet } from 'lucide-react'
import { Card, ErrorBox, PageHeader, Spinner, Table } from '../components/ui'
import { BarChart, ChartCard, DonutChart, HBarChart, Legend, palette, semantic } from '../components/charts'
import { api, fmt, num } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useI18n } from '../lib/i18n'

const n = (v: any) => Number(v || 0)
const BUCKETS = ['current', '1-30', '31-60', '61-90', '90+']
const BUCKET_COLORS = ['#059669', '#65a30d', '#d97706', '#ea580c', '#e11d48']

export default function Dashboard() {
  const { t, lang } = useI18n()
  const { hasPerm } = useAuth()
  const canReports = !!hasPerm('reports.read')
  const { data, isLoading, error } = useQuery({ queryKey: ['dashboard'], queryFn: () => api('/dashboard') })
  const start = data?.period_start, end = data?.as_of
  const trend = useQuery({ queryKey: ['dash-trend', end], queryFn: () => api(`/accounting/reports/trends?end=${end}&months=6`), enabled: canReports && !!end })
  const exp = useQuery({ queryKey: ['dash-exp', start, end], queryFn: () => api(`/accounting/reports/expense-breakdown?start=${start}&end=${end}`), enabled: canReports && !!end })
  const top = useQuery({ queryKey: ['dash-top', start, end], queryFn: () => api(`/accounting/reports/top-products?start=${start}&end=${end}&limit=5`), enabled: canReports && !!end })
  const aging = useQuery({ queryKey: ['dash-aging', end], queryFn: () => api(`/accounting/reports/aging?party_type=customer&as_of=${end}`), enabled: canReports && !!end })

  if (isLoading) return <Spinner />
  if (error) return <><PageHeader title={t('dashboard')} description={t('dashboardIntro')} /><ErrorBox error={error} /></>

  const tr: any[] = Array.isArray(trend.data) ? trend.data : []
  const spark = (k: string) => tr.map((r) => n(r[k]))
  const cards = [
    { title: t('sales'), value: fmt(data?.sales), icon: ShoppingCart, color: 'emerald', spark: spark('revenue') },
    { title: t('purchases'), value: fmt(data?.purchases), icon: ArrowDownToLine, color: 'blue' },
    { title: t('inventoryValue'), value: fmt(data?.inventory_value), icon: PackageCheck, color: 'violet' },
    { title: t('accountsReceivable'), value: fmt(data?.accounts_receivable), icon: Users, color: 'teal' },
    { title: t('accountsPayable'), value: fmt(data?.accounts_payable), icon: Wallet, color: 'amber' },
    { title: t('expenses'), value: fmt(data?.expenses), icon: ArrowUpFromLine, color: 'rose', spark: spark('expenses') },
    { title: t('netProfit'), value: fmt(data?.net_profit), icon: CircleDollarSign, color: n(data?.net_profit) >= 0 ? 'emerald' : 'rose', spark: spark('net_profit') },
    { title: t('lowStock'), value: num(data?.low_stock_count), icon: AlertTriangle, color: 'amber' },
  ]
  const counts = Object.entries(data?.counts || {})
  const recentJournals = Array.isArray(data?.recent_journals) ? data.recent_journals : []
  const lowStockCount = Number(data?.low_stock_count || 0)
  const agingRows: any[] = Array.isArray(aging.data) ? aging.data : []
  const agingData = BUCKETS.map((b, i) => ({ label: b === 'current' ? t('r_current') : b, value: agingRows.filter((r) => r.bucket === b).reduce((s, r) => s + n(r.open_amount), 0), color: BUCKET_COLORS[i] }))

  return (
    <div className="space-y-6">
      <PageHeader title={t('dashboard')} description={t('dashboardIntro')}>
        <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-3.5 py-2.5 shadow-sm shadow-slate-900/[0.02]">
          <CalendarRange size={17} className="shrink-0 text-emerald-700" />
          <div className="min-w-0">
            <div className="text-[11px] font-medium text-slate-500">{t('reportingPeriod')}</div>
            <div className="mt-0.5 whitespace-nowrap text-xs font-semibold text-slate-700" dir="ltr">{data?.period_start || '—'} <span className="px-1 text-slate-300">→</span> {data?.as_of || '—'}</div>
          </div>
        </div>
      </PageHeader>

      <section aria-label={t('quickSummary')} className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => <Card key={card.title} {...card} />)}
      </section>

      {canReports && (
        <>
          <div className="grid items-stretch gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,1fr)]">
            <ChartCard title={t('r_rev_vs_exp')} subtitle={t('d_last_6')} legend={<Legend items={[{ label: t('r_revenue'), color: palette[0] }, { label: t('r_expenses'), color: palette[1] }]} />} actions={<Link to="/reports" className="rounded-md text-xs font-semibold text-emerald-700 underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:ring-emerald-300">{t('d_view_report')}</Link>}>
              {trend.isLoading ? <Spinner /> : <BarChart ariaLabel={t('r_rev_vs_exp')} format={(v) => fmt(v)} data={tr.map((r) => ({ label: r.month, revenue: n(r.revenue), expenses: n(r.expenses) }))} series={[{ key: 'revenue', label: t('r_revenue') }, { key: 'expenses', label: t('r_expenses') }]} />}
            </ChartCard>
            <ChartCard title={t('r_expense_mix')} subtitle={t('d_month_to_date')}>
              {exp.isLoading ? <Spinner /> : <DonutChart ariaLabel={t('r_expense_mix')} centerLabel={t('r_expenses')} format={(v) => fmt(v)} data={(exp.data || []).map((e: any) => ({ label: lang === 'ar' ? e.name_ar : e.name_en, value: n(e.amount) }))} />}
            </ChartCard>
          </div>
          <div className="grid items-stretch gap-5 lg:grid-cols-2">
            <ChartCard title={t('r_top_products')} subtitle={t('d_month_to_date')}>
              {top.isLoading ? <Spinner /> : <HBarChart ariaLabel={t('r_top_products')} format={(v) => fmt(v)} data={(top.data || []).map((p: any) => ({ label: p.name, value: n(p.revenue), note: `× ${num(p.quantity)}` }))} />}
            </ChartCard>
            <ChartCard title={t('d_receivables_aging')} subtitle={`${t('asOf')} ${end}`}>
              {aging.isLoading ? <Spinner /> : <HBarChart ariaLabel={t('d_receivables_aging')} format={(v) => fmt(v)} data={agingData} />}
            </ChartCard>
          </div>
        </>
      )}

      <div className="grid items-start gap-5 2xl:grid-cols-[minmax(0,1.75fr)_minmax(300px,0.85fr)]">
        <section className="min-w-0">
          <div className="mb-3 flex items-end justify-between gap-3 px-0.5">
            <div>
              <h2 className="text-base font-bold tracking-tight text-slate-900">{t('recentJournalEntries')}</h2>
              <p className="mt-1 text-xs text-slate-500">{t('recentActivityCaption')}</p>
            </div>
            <span className="hidden items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 sm:inline-flex"><BookOpenText size={13} /> {recentJournals.length} {t('entries')}</span>
          </div>
          <Table
            columns={[
              { key: 'number', label: t('reference') },
              { key: 'posting_date', label: t('date') },
              { key: 'description', label: t('description'), className: 'min-w-48 max-w-80 truncate' },
              { key: 'status', label: t('status'), render: (row: any) => <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold ${row.status === 'posted' ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-800'}`}>{t(row.status)}</span> },
              { key: 'total', label: t('total'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (row: any) => fmt(row.lines?.reduce((sum: number, line: any) => sum + Number(line.debit || 0), 0)) },
            ]}
            rows={recentJournals}
          />
        </section>

        <aside className="space-y-4">
          <section className="overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm shadow-slate-900/[0.02]">
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-sm font-bold tracking-tight text-slate-900">{t('recordCounts')}</h2>
              <p className="mt-1 text-xs text-slate-500">{t('recordCountsCaption')}</p>
            </div>
            <div className="space-y-0.5 p-2">
              {counts.length ? counts.map(([key, value]) => (
                <div key={key} className="flex items-center justify-between gap-4 rounded-xl px-3 py-2.5 transition-colors hover:bg-slate-50">
                  <span className="truncate text-[13px] text-slate-600">{t(key)}</span>
                  <span className="min-w-8 text-end text-sm font-bold tabular-nums text-slate-800">{num(value)}</span>
                </div>
              )) : <div className="px-3 py-6 text-center text-sm text-slate-500">{t('empty')}</div>}
            </div>
          </section>
          <section className={`rounded-2xl border p-4 ${lowStockCount > 0 ? 'border-amber-200 bg-amber-50/80' : 'border-emerald-200 bg-emerald-50/70'}`}>
            <div className="flex items-start gap-3">
              <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${lowStockCount > 0 ? 'bg-amber-100 text-amber-700' : 'bg-emerald-100 text-emerald-700'}`}>{lowStockCount > 0 ? <AlertTriangle size={19} /> : <PackageCheck size={19} />}</div>
              <div className="min-w-0">
                <h2 className={`text-sm font-bold ${lowStockCount > 0 ? 'text-amber-950' : 'text-emerald-950'}`}>{t('lowStock')}</h2>
                <p className={`mt-1 text-xs leading-5 ${lowStockCount > 0 ? 'text-amber-900' : 'text-emerald-900'}`}>{lowStockCount > 0 ? t('lowStockCount', { count: num(lowStockCount) }) : t('noLowStock')}</p>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </div>
  )
}
