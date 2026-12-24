import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, Printer } from 'lucide-react'
import { api, fmt, num, today } from '../lib/api'
import { useI18n } from '../lib/i18n'
import { useAuth } from '../lib/auth'
import { Badge, Button, Card, ErrorBox, Input, PageHeader, Select, Spinner, Table } from '../components/ui'
import { AreaLineChart, BarChart, ChartCard, DonutChart, HBarChart, Legend, palette, semantic, StackedBars, WaterfallChart } from '../components/charts'

type Exportable = { filename: string; head: string[]; rows: (string | number)[][] } | null
type Ctx = { start: string; end: string; account: string; party: string; setExport: (e: Exportable) => void }

const REPORTS = [
  { group: 'r_group_performance', items: [['performance', 'r_performance'], ['income-statement', 'income_statement']] },
  { group: 'r_group_position', items: [['balance-sheet', 'balance_sheet'], ['cash-flow', 'cash_flow'], ['trial-balance', 'trial_balance']] },
  { group: 'r_group_operations', items: [['aging', 'aging'], ['valuation', 'valuation'], ['general-ledger', 'general_ledger']] },
] as const

const iso = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
function presets(t: (k: string) => string) {
  const n = new Date(), y = n.getFullYear(), m = n.getMonth(), q = Math.floor(m / 3) * 3
  return [
    { key: 'month', label: t('r_this_month'), start: iso(new Date(y, m, 1)), end: iso(n) },
    { key: 'prev', label: t('r_last_month'), start: iso(new Date(y, m - 1, 1)), end: iso(new Date(y, m, 0)) },
    { key: 'quarter', label: t('r_this_quarter'), start: iso(new Date(y, q, 1)), end: iso(n) },
    { key: 'year', label: t('r_this_year'), start: iso(new Date(y, 0, 1)), end: iso(n) },
    { key: 'last12', label: t('r_last_12'), start: iso(new Date(y, m - 11, 1)), end: iso(n) },
  ]
}

function useExport(ctx: Ctx, filename: string, head: string[], rows: (string | number)[][] | null) {
  const { setExport } = ctx
  useEffect(() => { setExport(rows ? { filename, head, rows } : null); return () => setExport(null) }, [rows ? JSON.stringify(rows) : null, filename])
}
function downloadCsv(e: NonNullable<Exportable>) {
  const esc = (v: any) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const csv = '\uFEFF' + [e.head, ...e.rows].map((r) => r.map(esc).join(',')).join('\r\n')   // BOM → Arabic opens correctly in Excel
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  a.download = `${e.filename}.csv`; a.click(); URL.revokeObjectURL(a.href)
}
const pct = (a: number, b: number) => (b ? `${((a / b) * 100).toFixed(1)}%` : '—')
const n = (v: any) => Number(v || 0)

function Statement({ rows }: { rows: { label: string; value: number; kind?: 'sub' | 'total' | 'minus' }[] }) {
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200/90 bg-white">
      <table className="w-full text-sm">
        <tbody>
          {rows.map((r) => (
            <tr key={r.label} className={r.kind === 'total' ? 'bg-slate-900 text-white' : r.kind === 'sub' ? 'bg-slate-50 font-semibold' : 'border-t border-slate-100 text-slate-600 first:border-t-0'}>
              <th scope="row" className={`px-4 py-3 text-start font-medium ${r.kind === 'minus' ? 'ps-8' : ''}`}>{r.label}</th>
              <td className="whitespace-nowrap px-4 py-3 text-end tabular-nums" dir="ltr">{r.kind === 'minus' ? `(${fmt(Math.abs(r.value))})` : fmt(r.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
const Grid = ({ children, cols = 'lg:grid-cols-2' }: any) => <div className={`grid gap-4 ${cols}`}>{children}</div>
const Kpis = ({ children }: any) => <div className="mb-4 grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">{children}</div>
function Load({ q, children }: any) {
  if (q.isLoading) return <Spinner />
  if (q.error) return <ErrorBox error={q.error} />
  return q.data ? children(q.data) : null
}

/* ─────────── performance overview ─────────── */
function Performance(ctx: Ctx) {
  const { t, lang } = useI18n()
  const { start, end } = ctx
  const inc = useQuery({ queryKey: ['rp-inc', start, end], queryFn: () => api(`/accounting/reports/income-statement?start=${start}&end=${end}`) })
  const trend = useQuery({ queryKey: ['rp-trend', end], queryFn: () => api(`/accounting/reports/trends?end=${end}&months=12`) })
  const exp = useQuery({ queryKey: ['rp-exp', start, end], queryFn: () => api(`/accounting/reports/expense-breakdown?start=${start}&end=${end}`) })
  const top = useQuery({ queryKey: ['rp-top', start, end], queryFn: () => api(`/accounting/reports/top-products?start=${start}&end=${end}&limit=6`) })
  const rows = trend.data ? trend.data.map((r: any) => [r.month, n(r.revenue), n(r.cogs), n(r.gross_profit), n(r.expenses), n(r.net_profit)]) : null
  useExport(ctx, `performance-${end}`, [t('r_month'), t('r_revenue'), t('r_cogs'), t('r_gross'), t('r_expenses'), t('netProfit')], rows)
  const d = inc.data
  return (
    <>
      {d && <Kpis>
        <Card title={t('r_revenue')} value={fmt(d.net_revenue)} color="emerald" />
        <Card title={t('r_gross')} value={fmt(d.gross_profit)} detail={`${t('r_margin')} ${pct(n(d.gross_profit), n(d.net_revenue))}`} color="teal" />
        <Card title={t('r_expenses')} value={fmt(d.operating_expenses)} color="amber" />
        <Card title={t('netProfit')} value={fmt(d.net_profit)} detail={`${t('r_margin')} ${pct(n(d.net_profit), n(d.net_revenue))}`} color={n(d.net_profit) >= 0 ? 'emerald' : 'rose'} />
      </Kpis>}
      <ErrorBox error={inc.error || trend.error} />
      <div className="space-y-4">
        <ChartCard title={t('r_rev_vs_exp')} subtitle={t('r_last_12_caption')} legend={<Legend items={[{ label: t('r_revenue'), color: palette[0] }, { label: t('r_expenses'), color: palette[1] }]} />}>
          {trend.isLoading ? <Spinner /> : <BarChart ariaLabel={t('r_rev_vs_exp')} format={(v) => fmt(v)} data={(trend.data || []).map((r: any) => ({ label: r.month, revenue: n(r.revenue), expenses: n(r.expenses) }))} series={[{ key: 'revenue', label: t('r_revenue') }, { key: 'expenses', label: t('r_expenses') }]} />}
        </ChartCard>
        <Grid>
          <ChartCard title={t('netProfit')} subtitle={t('r_trend_caption')}>
            <AreaLineChart ariaLabel={t('netProfit')} format={(v) => fmt(v)} data={(trend.data || []).map((r: any) => ({ label: r.month, net: n(r.net_profit) }))} series={[{ key: 'net', label: t('netProfit'), color: semantic.positive }]} />
          </ChartCard>
          <ChartCard title={t('r_expense_mix')} subtitle={`${start} → ${end}`}>
            <DonutChart ariaLabel={t('r_expense_mix')} centerLabel={t('r_expenses')} format={(v) => fmt(v)} data={(exp.data || []).map((e: any) => ({ label: lang === 'ar' ? e.name_ar : e.name_en, value: n(e.amount) }))} />
          </ChartCard>
        </Grid>
        <ChartCard title={t('r_top_products')} subtitle={`${start} → ${end}`}>
          <HBarChart ariaLabel={t('r_top_products')} format={(v) => fmt(v)} data={(top.data || []).map((p: any) => ({ label: p.name, value: n(p.revenue), note: `× ${num(p.quantity)}` }))} />
        </ChartCard>
      </div>
    </>
  )
}

/* ─────────── income statement ─────────── */
function IncomeStatement(ctx: Ctx) {
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['rp-is', ctx.start, ctx.end], queryFn: () => api(`/accounting/reports/income-statement?start=${ctx.start}&end=${ctx.end}`) })
  const d = q.data
  const lines = d && [
    [t('r_sales'), n(d.sales)], [t('r_sales_returns'), -n(d.sales_returns)], [t('r_net_revenue'), n(d.net_revenue)], [t('r_cogs'), -n(d.cogs)], [t('r_gross'), n(d.gross_profit)],
    [t('r_opex'), -n(d.operating_expenses)], [t('r_other_income'), n(d.other_income)], [t('netProfit'), n(d.net_profit)],
  ] as [string, number][]
  useExport(ctx, `income-statement-${ctx.end}`, [t('description'), t('amount')], lines)
  return <Load q={q}>{(d: any) => (
    <>
      <Kpis>
        <Card title={t('r_net_revenue')} value={fmt(d.net_revenue)} color="emerald" />
        <Card title={t('r_gross')} value={fmt(d.gross_profit)} detail={`${t('r_margin')} ${pct(n(d.gross_profit), n(d.net_revenue))}`} color="teal" />
        <Card title={t('r_opex')} value={fmt(d.operating_expenses)} color="amber" />
        <Card title={t('netProfit')} value={fmt(d.net_profit)} detail={`${t('r_margin')} ${pct(n(d.net_profit), n(d.net_revenue))}`} color={n(d.net_profit) >= 0 ? 'emerald' : 'rose'} />
      </Kpis>
      <Grid cols="lg:grid-cols-[1.25fr_1fr]">
        <ChartCard title={t('r_profit_bridge')} subtitle={t('r_profit_bridge_caption')}>
          <WaterfallChart ariaLabel={t('r_profit_bridge')} format={(v) => fmt(v)} steps={[
            { label: t('r_net_revenue'), value: n(d.net_revenue), kind: 'total' }, { label: t('r_cogs'), value: -n(d.cogs), kind: 'delta' }, { label: t('r_gross'), value: n(d.gross_profit), kind: 'total' },
            { label: t('r_opex'), value: -n(d.operating_expenses), kind: 'delta' }, { label: t('r_other_income'), value: n(d.other_income), kind: 'delta' }, { label: t('netProfit'), value: n(d.net_profit), kind: 'total' }]} />
        </ChartCard>
        <Statement rows={[
          { label: t('r_sales'), value: n(d.sales) }, { label: t('r_sales_returns'), value: n(d.sales_returns), kind: 'minus' }, { label: t('r_net_revenue'), value: n(d.net_revenue), kind: 'sub' },
          { label: t('r_cogs'), value: n(d.cogs), kind: 'minus' }, { label: t('r_gross'), value: n(d.gross_profit), kind: 'sub' }, { label: t('r_opex'), value: n(d.operating_expenses), kind: 'minus' },
          { label: t('r_other_income'), value: n(d.other_income) }, { label: t('netProfit'), value: n(d.net_profit), kind: 'total' }]} />
      </Grid>
    </>)}</Load>
}

/* ─────────── balance sheet ─────────── */
function BalanceSheet(ctx: Ctx) {
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['rp-bs', ctx.end], queryFn: () => api(`/accounting/reports/balance-sheet?as_of=${ctx.end}`) })
  const d = q.data
  useExport(ctx, `balance-sheet-${ctx.end}`, [t('description'), t('amount')], d && [[t('r_assets'), n(d.assets)], [t('r_liabilities'), n(d.liabilities)], [t('r_equity_accounts'), n(d.equity_accounts)], [t('r_year_profit'), n(d.current_year_profit)], [t('r_equity'), n(d.equity)]])
  return <Load q={q}>{(d: any) => (
    <>
      <Kpis>
        <Card title={t('r_assets')} value={fmt(d.assets)} color="teal" />
        <Card title={t('r_liabilities')} value={fmt(d.liabilities)} color="amber" />
        <Card title={t('r_equity')} value={fmt(d.equity)} color="violet" />
        <Card title={t('balanced')} value={<Badge value={d.balanced ? 'balanced' : 'difference'} />} color={d.balanced ? 'emerald' : 'rose'} />
      </Kpis>
      <Grid>
        <ChartCard title={t('r_bs_structure')} subtitle={`${t('asOf')} ${ctx.end}`}>
          <StackedBars ariaLabel={t('r_bs_structure')} format={(v) => fmt(v)} rows={[
            { label: t('r_assets'), segments: [{ label: t('r_assets'), value: n(d.assets), color: palette[0] }] },
            { label: `${t('r_liabilities')} + ${t('r_equity')}`, segments: [{ label: t('r_liabilities'), value: n(d.liabilities), color: palette[1] }, { label: t('r_equity_accounts'), value: n(d.equity_accounts), color: palette[2] }, { label: t('r_year_profit'), value: n(d.current_year_profit), color: palette[4] }] }]} />
        </ChartCard>
        <Statement rows={[
          { label: t('r_assets'), value: n(d.assets), kind: 'sub' }, { label: t('r_liabilities'), value: n(d.liabilities) }, { label: t('r_equity_accounts'), value: n(d.equity_accounts) },
          { label: t('r_year_profit'), value: n(d.current_year_profit) }, { label: t('r_equity'), value: n(d.equity), kind: 'sub' }, { label: `${t('r_liabilities')} + ${t('r_equity')}`, value: n(d.liabilities) + n(d.equity), kind: 'total' }]} />
      </Grid>
    </>)}</Load>
}

/* ─────────── cash flow ─────────── */
function CashFlow(ctx: Ctx) {
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['rp-cf', ctx.start, ctx.end], queryFn: () => api(`/accounting/reports/cash-flow?start=${ctx.start}&end=${ctx.end}`) })
  const d = q.data
  useExport(ctx, `cash-flow-${ctx.end}`, [t('description'), t('amount')], d && [[t('r_opening_cash'), n(d.opening_cash)], [t('r_operating'), n(d.operating)], [t('r_investing'), n(d.investing)], [t('r_financing'), n(d.financing)], [t('r_closing_cash'), n(d.closing_cash)]])
  return <Load q={q}>{(d: any) => (
    <>
      <Kpis>
        <Card title={t('r_opening_cash')} value={fmt(d.opening_cash)} color="slate" />
        <Card title={t('r_net_change')} value={fmt(d.net_change)} color={n(d.net_change) >= 0 ? 'emerald' : 'rose'} />
        <Card title={t('r_closing_cash')} value={fmt(d.closing_cash)} color="teal" />
        <Card title={t('r_reconciled')} value={<Badge value={d.reconciled ? 'balanced' : 'difference'} />} color={d.reconciled ? 'emerald' : 'rose'} />
      </Kpis>
      <Grid cols="lg:grid-cols-[1.25fr_1fr]">
        <ChartCard title={t('r_cash_bridge')} subtitle={`${ctx.start} → ${ctx.end}`}>
          <WaterfallChart ariaLabel={t('r_cash_bridge')} format={(v) => fmt(v)} steps={[
            { label: t('r_opening_cash'), value: n(d.opening_cash), kind: 'total' }, { label: t('r_operating'), value: n(d.operating), kind: 'delta' }, { label: t('r_investing'), value: n(d.investing), kind: 'delta' },
            { label: t('r_financing'), value: n(d.financing), kind: 'delta' }, { label: t('r_closing_cash'), value: n(d.closing_cash), kind: 'total' }]} />
        </ChartCard>
        <Statement rows={[
          { label: t('r_opening_cash'), value: n(d.opening_cash), kind: 'sub' }, { label: t('r_operating'), value: n(d.operating) }, { label: t('r_investing'), value: n(d.investing) },
          { label: t('r_financing'), value: n(d.financing) }, { label: t('r_net_change'), value: n(d.net_change), kind: 'sub' }, { label: t('r_closing_cash'), value: n(d.closing_cash), kind: 'total' }]} />
      </Grid>
    </>)}</Load>
}

/* ─────────── trial balance ─────────── */
function TrialBalance(ctx: Ctx) {
  const { t, lang } = useI18n()
  const q = useQuery({ queryKey: ['rp-tb', ctx.start, ctx.end], queryFn: () => api(`/accounting/reports/trial-balance?start=${ctx.start}&end=${ctx.end}&active_only=true`) })
  const rows = q.data?.rows
  useExport(ctx, `trial-balance-${ctx.end}`, [t('code'), t('name'), t('r_open_dr'), t('r_open_cr'), t('r_move_dr'), t('r_move_cr'), t('r_end_dr'), t('r_end_cr')],
    rows ? rows.map((r: any) => [r.code, lang === 'ar' ? r.name_ar : r.name_en, n(r.opening_debit), n(r.opening_credit), n(r.period_debit), n(r.period_credit), n(r.ending_debit), n(r.ending_credit)]) : null)
  const byType = useMemo(() => {
    const m: Record<string, number> = {}
    ;(rows || []).forEach((r: any) => { m[r.type] = (m[r.type] || 0) + n(r.period_debit) + n(r.period_credit) })
    return Object.entries(m).map(([type, value]) => ({ label: t(`r_type_${type}`), value }))
  }, [rows, lang])
  return <Load q={q}>{(d: any) => (
    <>
      <Kpis>
        <Card title={t('r_total_debit')} value={fmt(d.totals.ending_debit)} color="teal" />
        <Card title={t('r_total_credit')} value={fmt(d.totals.ending_credit)} color="violet" />
        <Card title={t('r_period_activity')} value={fmt(d.totals.period_debit)} color="slate" />
        <Card title={t('balanced')} value={<Badge value={d.balanced ? 'balanced' : 'difference'} />} color={d.balanced ? 'emerald' : 'rose'} />
      </Kpis>
      <div className="space-y-4">
        <ChartCard title={t('r_activity_by_type')} subtitle={`${ctx.start} → ${ctx.end}`}><DonutChart ariaLabel={t('r_activity_by_type')} centerLabel={t('r_period_activity')} format={(v) => fmt(v)} data={byType} /></ChartCard>
        <Table rows={d.rows} columns={[
          { key: 'code', label: t('code') }, { key: 'name', label: t('name'), render: (r: any) => (lang === 'ar' ? r.name_ar : r.name_en) },
          ...(['opening_debit', 'opening_credit', 'period_debit', 'period_credit', 'ending_debit', 'ending_credit'] as const).map((k, i) => ({ key: k, label: t(['r_open_dr', 'r_open_cr', 'r_move_dr', 'r_move_cr', 'r_end_dr', 'r_end_cr'][i]), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => (n(r[k]) ? fmt(r[k]) : <span className="text-slate-300">—</span>) }))]} />
      </div>
    </>)}</Load>
}

/* ─────────── general ledger ─────────── */
function GeneralLedger(ctx: Ctx) {
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['rp-gl', ctx.start, ctx.end, ctx.account], queryFn: () => api(`/accounting/reports/general-ledger?start=${ctx.start}&end=${ctx.end}${ctx.account ? `&account_id=${ctx.account}` : ''}`) })
  const rows = q.data?.rows
  useExport(ctx, `general-ledger-${ctx.end}`, [t('date'), t('r_entry'), t('r_account'), t('description'), t('r_debit'), t('r_credit'), t('r_balance')],
    rows ? rows.map((r: any) => [r.posting_date, r.entry_number, r.account_code, r.description, n(r.debit), n(r.credit), n(r.running_balance)]) : null)
  return <Load q={q}>{(d: any) => {
    const dr = d.rows.reduce((s: number, r: any) => s + n(r.debit), 0), cr = d.rows.reduce((s: number, r: any) => s + n(r.credit), 0)
    return (
      <>
        <Kpis>
          <Card title={t('r_debit')} value={fmt(dr)} color="teal" /><Card title={t('r_credit')} value={fmt(cr)} color="violet" />
          <Card title={t('r_net_movement')} value={fmt(dr - cr)} color="slate" /><Card title={t('r_lines')} value={num(d.rows.length)} color="slate" />
        </Kpis>
        <div className="space-y-4">
          {ctx.account && d.rows.length > 1 && <ChartCard title={t('r_balance_trend')}><AreaLineChart ariaLabel={t('r_balance_trend')} format={(v) => fmt(v)} data={d.rows.map((r: any, i: number) => ({ label: r.posting_date, bal: n(r.running_balance), i }))} series={[{ key: 'bal', label: t('r_balance') }]} /></ChartCard>}
          <Table rows={d.rows} columns={[
            { key: 'posting_date', label: t('date') }, { key: 'entry_number', label: t('r_entry') }, { key: 'account_code', label: t('r_account') }, { key: 'description', label: t('description'), className: 'min-w-48 max-w-96 truncate' },
            { key: 'debit', label: t('r_debit'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => (n(r.debit) ? fmt(r.debit) : '') },
            { key: 'credit', label: t('r_credit'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => (n(r.credit) ? fmt(r.credit) : '') },
            { key: 'running_balance', label: t('r_balance'), className: 'text-end font-semibold tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.running_balance) }]} />
        </div>
      </>)
  }}</Load>
}

/* ─────────── receivable / payable aging ─────────── */
const BUCKETS = ['current', '1-30', '31-60', '61-90', '90+']
const BUCKET_COLORS = ['#059669', '#65a30d', '#d97706', '#ea580c', '#e11d48']
function Aging(ctx: Ctx) {
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['rp-ag', ctx.party, ctx.end], queryFn: () => api(`/accounting/reports/aging?party_type=${ctx.party}&as_of=${ctx.end}`) })
  useExport(ctx, `aging-${ctx.party}-${ctx.end}`, [t('reference'), t('r_party'), t('r_due'), t('r_open'), t('r_days_overdue'), t('r_bucket')],
    q.data ? q.data.map((r: any) => [r.number, r.party_name, r.due_date, n(r.open_amount), r.days_overdue, r.bucket]) : null)
  return <Load q={q}>{(rows: any[]) => {
    const total = rows.reduce((s, r) => s + n(r.open_amount), 0), overdue = rows.filter((r) => r.bucket !== 'current').reduce((s, r) => s + n(r.open_amount), 0)
    const by = BUCKETS.map((b, i) => ({ label: b === 'current' ? t('r_current') : b, value: rows.filter((r) => r.bucket === b).reduce((s, r) => s + n(r.open_amount), 0), color: BUCKET_COLORS[i], note: `· ${rows.filter((r) => r.bucket === b).length}` }))
    return (
      <>
        <Kpis>
          <Card title={t('r_total_open')} value={fmt(total)} color="teal" /><Card title={t('r_overdue')} value={fmt(overdue)} detail={pct(overdue, total)} color={overdue ? 'rose' : 'emerald'} />
          <Card title={t('r_documents')} value={num(rows.length)} color="slate" /><Card title={t('r_oldest')} value={`${num(Math.max(0, ...rows.map((r) => n(r.days_overdue))))} ${t('r_days')}`} color="amber" />
        </Kpis>
        <div className="space-y-4">
          <ChartCard title={t('r_aging_buckets')} subtitle={`${t('asOf')} ${ctx.end}`}><HBarChart ariaLabel={t('r_aging_buckets')} format={(v) => fmt(v)} data={by} /></ChartCard>
          <Table rows={rows} columns={[{ key: 'number', label: t('reference') }, { key: 'party_name', label: t('r_party') }, { key: 'due_date', label: t('r_due') },
            { key: 'open_amount', label: t('r_open'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.open_amount) }, { key: 'days_overdue', label: t('r_days_overdue'), className: 'text-end tabular-nums', headerClassName: 'text-end' },
            { key: 'bucket', label: t('r_bucket'), render: (r: any) => <span className="rounded-full px-2.5 py-1 text-[11px] font-semibold text-white" style={{ background: BUCKET_COLORS[BUCKETS.indexOf(r.bucket)] }}>{r.bucket === 'current' ? t('r_current') : r.bucket}</span> }]} />
        </div>
      </>)
  }}</Load>
}

/* ─────────── inventory valuation ─────────── */
function Valuation(ctx: Ctx) {
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['rp-val'], queryFn: () => api('/accounting/reports/inventory-valuation') })
  useExport(ctx, `inventory-valuation-${ctx.end}`, ['SKU', t('product'), t('quantity'), t('r_avg_cost'), t('r_value')], q.data ? q.data.map((r: any) => [r.sku, r.name, n(r.quantity), n(r.average_cost), n(r.total_value)]) : null)
  return <Load q={q}>{(rows: any[]) => {
    const sorted = [...rows].sort((a, b) => n(b.total_value) - n(a.total_value)), total = sorted.reduce((s, r) => s + n(r.total_value), 0)
    const head = sorted.slice(0, 6), rest = sorted.slice(6).reduce((s, r) => s + n(r.total_value), 0)
    return (
      <>
        <Kpis>
          <Card title={t('inventoryValue')} value={fmt(total)} color="violet" /><Card title={t('r_products')} value={num(rows.length)} color="slate" />
          <Card title={t('r_top_share')} value={pct(n(sorted[0]?.total_value), total)} detail={sorted[0]?.name} color="amber" /><Card title={t('lowStock')} value={num(rows.filter((r) => n(r.quantity) <= 0).length)} detail={t('r_out_of_stock')} color="rose" />
        </Kpis>
        <div className="space-y-4">
          <Grid>
            <ChartCard title={t('r_value_by_product')}><HBarChart ariaLabel={t('r_value_by_product')} color={palette[2]} format={(v) => fmt(v)} data={head.map((r) => ({ label: r.name, value: n(r.total_value) }))} /></ChartCard>
            <ChartCard title={t('r_value_share')}><DonutChart ariaLabel={t('r_value_share')} centerLabel={t('inventoryValue')} format={(v) => fmt(v)} data={[...head.map((r) => ({ label: r.name, value: n(r.total_value) })), { label: t('r_other'), value: rest, color: '#cbd5e1' }]} /></ChartCard>
          </Grid>
          <Table rows={sorted} columns={[{ key: 'sku', label: 'SKU' }, { key: 'name', label: t('product') },
            { key: 'quantity', label: t('quantity'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => num(r.quantity) },
            { key: 'average_cost', label: t('r_avg_cost'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.average_cost) },
            { key: 'total_value', label: t('r_value'), className: 'text-end font-semibold tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.total_value) }]} />
        </div>
      </>)
  }}</Load>
}

const VIEWS: Record<string, (c: Ctx) => JSX.Element> = { performance: Performance, 'income-statement': IncomeStatement, 'balance-sheet': BalanceSheet, 'cash-flow': CashFlow, 'trial-balance': TrialBalance, 'general-ledger': GeneralLedger, aging: Aging, valuation: Valuation }

export default function Reports() {
  const { t, lang } = useI18n()
  const { company } = useAuth()
  const [report, setReport] = useState('performance')
  const [start, setStart] = useState(today().slice(0, 8) + '01')
  const [end, setEnd] = useState(today())
  const [account, setAccount] = useState('')
  const [party, setParty] = useState('customer')
  const [exp, setExp] = useState<Exportable>(null)
  const accounts = useQuery({ queryKey: ['accounts'], queryFn: () => api('/accounting/accounts'), enabled: report === 'general-ledger' })
  const View = VIEWS[report]
  const ps = presets(t)
  const needsStart = !['balance-sheet', 'aging', 'valuation'].includes(report)
  const invalid = needsStart && start > end

  return (
    <div>
      <PageHeader title={t('reports')} description={t('r_intro')}>
        <Button variant="secondary" disabled={!exp} onClick={() => exp && downloadCsv(exp)} className="print:hidden"><Download size={16} />{t('r_export_csv')}</Button>
        <Button variant="secondary" onClick={() => window.print()} className="print:hidden"><Printer size={16} />{t('r_print')}</Button>
      </PageHeader>

      <nav aria-label={t('reports')} className="mb-4 space-y-2 print:hidden">
        {REPORTS.map((g) => (
          <div key={g.group} className="flex flex-wrap items-center gap-2">
            <span className="w-24 shrink-0 text-xs font-semibold text-slate-400">{t(g.group)}</span>
            {g.items.map(([key, label]) => (
              <button key={key} type="button" aria-pressed={report === key} onClick={() => setReport(key)}
                className={`min-h-9 rounded-full border px-3.5 text-[13px] font-semibold transition focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-emerald-200 ${report === key ? 'border-emerald-700 bg-emerald-700 text-white' : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50'}`}>{t(label)}</button>
            ))}
          </div>
        ))}
      </nav>

      <div className="mb-5 rounded-2xl border border-slate-200/90 bg-white p-4 print:hidden">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {needsStart && <Input label={t('r_from')} type="date" value={start} max={end} onChange={(e: any) => setStart(e.target.value)} />}
          <Input label={needsStart ? t('r_to') : t('asOf')} type="date" value={end} min={needsStart ? start : undefined} onChange={(e: any) => setEnd(e.target.value)} />
          {report === 'general-ledger' && (
            <Select label={t('r_account')} value={account} onChange={(e: any) => setAccount(e.target.value)}>
              <option value="">{t('r_all')}</option>{accounts.data?.map((a: any) => <option key={a.id} value={a.id}>{a.code} · {lang === 'ar' ? a.name_ar : a.name_en}</option>)}
            </Select>)}
          {report === 'aging' && (
            <Select label={t('r_party_type')} value={party} onChange={(e: any) => setParty(e.target.value)}><option value="customer">{t('customers')}</option><option value="supplier">{t('suppliers')}</option></Select>)}
        </div>
        {needsStart && (
          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label={t('r_quick_ranges')}>
            {ps.map((p) => {
              const on = p.start === start && p.end === end
              return <button key={p.key} type="button" aria-pressed={on} onClick={() => { setStart(p.start); setEnd(p.end) }} className={`min-h-8 rounded-lg px-3 text-xs font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 ${on ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}>{p.label}</button>
            })}
          </div>)}
        {invalid && <p role="alert" className="mt-3 text-xs font-medium text-rose-700">{t('r_range_invalid')}</p>}
      </div>

      <div className="hidden print:mb-4 print:block">{company && <div className="mb-3 flex items-center gap-3 border-b border-slate-300 pb-3">{company.logo_data && <img src={company.logo_data} alt="" className="h-12 w-12 object-contain" />}<div><div className="text-base font-bold">{company.trade_name || company.name}</div><div className="text-xs text-slate-600">{[company.tax_number && `${t('s_tax_no')}: ${company.tax_number}`, company.address, company.city, company.country, company.phone].filter(Boolean).join(' · ')}</div></div></div>}<h2 className="text-xl font-bold">{t('reports')} — {t(REPORTS.flatMap((g) => g.items).find((i) => i[0] === report)![1])}</h2><p className="text-sm text-slate-500">{needsStart ? `${start} → ${end}` : end}</p></div>
      {!invalid && <View start={start} end={end} account={account} party={party} setExport={setExp} />}
    </div>
  )
}
