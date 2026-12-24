import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, Search } from 'lucide-react'
import { api, fmt, num, today } from '../lib/api'
import { useI18n } from '../lib/i18n'
import { downloadCsv } from '../lib/csv'
import { Button, ErrorBox, Input, PageHeader, Select, Spinner, Table } from '../components/ui'

const chip = { received: 'bg-emerald-50 text-emerald-800', pending: 'bg-amber-50 text-amber-800', cancelled: 'bg-slate-100 text-slate-600' } as Record<string, string>

/** Purchases & imports register: answers "which company did we buy from, on which supplier invoice, what, how much, in what currency, and has it arrived?" */
export default function PurchaseRegister() {
  const { t } = useI18n()
  const [q, setQ] = useState(''); const [start, setStart] = useState(today().slice(0, 4) + '-01-01'); const [end, setEnd] = useState(today()); const [supplier, setSupplier] = useState(''); const [imports, setImports] = useState(false)
  const suppliers = useQuery({ queryKey: ['/suppliers'], queryFn: () => api('/suppliers?page_size=200') })
  const qs = `start=${start}&end=${end}&q=${encodeURIComponent(q)}&imports_only=${imports}${supplier ? `&supplier_id=${supplier}` : ''}&page_size=200`
  const reg = useQuery({ queryKey: ['purchase-register', qs], queryFn: () => api(`/purchases/register?${qs}`) })
  const rows: any[] = Array.isArray(reg.data) ? reg.data : []
  const summary = (r: any) => r.items.map((i: any) => `${i.name} × ${num(i.quantity)}`).join('، ')
  const total = rows.filter((r) => r.status !== 'cancelled').reduce((s, r) => s + Number(r.total), 0)
  const exportCsv = () => downloadCsv(`purchase-register-${end}`, [t('date'), '#', t('g_import_no'), t('supplier'), t('g_country'), t('p_supplier_invoice'), t('g_items'), t('p_currency'), t('g_foreign_total'), t('total'), t('p_landed_total'), t('g_receipt')],
    rows.map((r) => [r.invoice_date, r.number, r.import_number || '', r.supplier_name, r.supplier_country, r.supplier_invoice_no, summary(r), r.currency, r.foreign_total, r.total, r.landed_cost_total, t(`g_${r.receipt_status}`)]))
  return (
    <div>
      <PageHeader title={t('g_title')} description={t('g_intro')}>
        <Button variant="secondary" onClick={exportCsv} disabled={!rows.length}><Download size={16} />{t('r_export_csv')}</Button>
      </PageHeader>
      <div className="mb-4 grid gap-3 rounded-2xl border border-slate-200/90 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
        <label className="flex min-h-11 items-center gap-2.5 rounded-xl border border-slate-200 bg-white px-3.5 text-slate-500 focus-within:border-emerald-400 focus-within:ring-4 focus-within:ring-emerald-500/10 lg:col-span-2">
          <Search size={17} className="shrink-0" /><input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('g_search')} aria-label={t('g_search')} className="w-full bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-400" />
        </label>
        <Select label={t('supplier')} value={supplier} onChange={(e: any) => setSupplier(e.target.value)}><option value="">{t('r_all')}</option>{suppliers.data?.items?.map((s: any) => <option key={s.id} value={s.id}>{s.name}</option>)}</Select>
        <Input label={t('r_from')} type="date" value={start} max={end} onChange={(e: any) => setStart(e.target.value)} />
        <Input label={t('r_to')} type="date" value={end} min={start} onChange={(e: any) => setEnd(e.target.value)} />
        <label className="flex items-center gap-2 text-sm font-medium text-slate-700 sm:col-span-2 lg:col-span-5"><input type="checkbox" checked={imports} onChange={(e) => setImports(e.target.checked)} className="h-4 w-4 accent-emerald-700" />{t('g_imports_only')}</label>
      </div>
      <ErrorBox error={reg.error} />
      {reg.isLoading ? <Spinner /> : (
        <>
          <p className="mb-3 text-xs font-medium text-slate-500" aria-live="polite">{rows.length} {t('records')} · {t('total')}: <span className="font-bold text-slate-800 tabular-nums">{fmt(total)}</span></p>
          <Table rows={rows} columns={[
            { key: 'invoice_date', label: t('date') },
            { key: 'number', label: '#', render: (r: any) => <span className="font-semibold">{r.number}{r.import_number && <span className="ms-2 rounded-full bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-800">{r.import_number}</span>}</span> },
            { key: 'supplier_name', label: t('supplier'), render: (r: any) => <span>{r.supplier_name}{r.supplier_country && <span className="block text-xs text-slate-500">{r.supplier_country}</span>}</span> },
            { key: 'supplier_invoice_no', label: t('p_supplier_invoice') },
            { key: 'items', label: t('g_items'), className: 'min-w-56 max-w-80', render: (r: any) => <span className="line-clamp-2 text-xs text-slate-600" title={summary(r)}>{summary(r)}</span> },
            { key: 'currency', label: t('p_currency'), render: (r: any) => (r.is_import || Number(r.exchange_rate) !== 1 ? <span>{r.currency}<span className="block text-xs text-slate-500">{fmt(r.foreign_total, r.currency)}</span></span> : r.currency) },
            { key: 'total', label: t('total'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.total) },
            { key: 'landed_cost_total', label: t('p_landed_total'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => (Number(r.landed_cost_total) ? fmt(r.landed_cost_total) : <span className="text-slate-300">—</span>) },
            { key: 'receipt_status', label: t('g_receipt'), render: (r: any) => <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${chip[r.receipt_status]}`}>{t(`g_${r.receipt_status}`)}</span> },
          ]} />
        </>)}
    </div>
  )
}
