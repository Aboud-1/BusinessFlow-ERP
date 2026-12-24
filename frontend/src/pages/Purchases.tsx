import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle, Eye, Plus, Trash2, XCircle } from 'lucide-react'
import { api, fmt, num, today, uid } from '../lib/api'
import { useI18n } from '../lib/i18n'
import { useAuth } from '../lib/auth'
import { currencyOptions } from '../lib/currencies'
import { Badge, Button, ErrorBox, Input, Modal, PageHeader, Select, Spinner, Table, Textarea, useToast } from '../components/ui'
import Attachments from '../components/Attachments'

const COST_TYPES = ['freight', 'insurance', 'customs', 'clearance', 'other']
const PAID_FROM = ['accrued', 'cash', 'bank']
const emptyLine = () => ({ product_id: '', quantity: 1, unit_price: 0, tax_rate: 0 })
const emptyCost = () => ({ cost_type: 'freight', description: '', amount: 0, in_base_currency: false, paid_from: 'accrued' })
const emptyImport = { origin_country: '', shipping_country: '', loading_port: '', discharge_port: '', shipping_company: '', bill_of_lading: '', container_no: '', customs_declaration_no: '', shipping_date: '', arrival_date: '' }
const n = (v: any) => Number(v || 0)

function Section({ title, children, aside }: any) {
  return (
    <fieldset className="rounded-2xl border border-slate-200 p-4">
      <legend className="flex items-center gap-3 px-2 text-sm font-bold text-slate-900">{title}{aside}</legend>
      {children}
    </fieldset>
  )
}
const Fact = ({ label, children }: any) => (children ? <div><div className="text-xs text-slate-500">{label}</div><div className="mt-0.5 text-sm font-medium text-slate-800" dir="auto">{children}</div></div> : null)

export default function Purchases() {
  const { t, lang } = useI18n(); const { hasPerm, company } = useAuth(); const qc = useQueryClient(); const toast = useToast()
  const base = (company?.base_currency || 'USD').toUpperCase()
  const [open, setOpen] = useState(false); const [detail, setDetail] = useState<any>(null); const [cancel, setCancel] = useState<any>(null)
  const [reason, setReason] = useState(''); const [rdate, setRdate] = useState(today())
  const blank = () => ({ supplier_id: '', warehouse_id: '', invoice_date: today(), due_date: '', supplier_invoice_no: '', currency: base, exchange_rate: 1, note: '', is_import: false, import_info: { ...emptyImport }, costs: [] as any[], lines: [emptyLine()] })
  const [form, setForm] = useState<any>(blank())
  const inv = useQuery({ queryKey: ['/purchases'], queryFn: () => api('/purchases/invoices') })
  const products = useQuery({ queryKey: ['products-all'], queryFn: () => api('/products?page_size=200') })
  const suppliers = useQuery({ queryKey: ['/suppliers'], queryFn: () => api('/suppliers?page_size=200') })
  const wh = useQuery({ queryKey: ['warehouses'], queryFn: () => api('/warehouses') })
  const foreign = form.currency !== base
  const supplier = suppliers.data?.items?.find((s: any) => String(s.id) === String(form.supplier_id))

  const totals = useMemo(() => {
    const rate = foreign ? n(form.exchange_rate) : 1
    const fgoods = form.lines.reduce((s: number, l: any) => s + n(l.quantity) * n(l.unit_price), 0)
    const goods = fgoods * rate
    const tax = form.lines.reduce((s: number, l: any) => s + n(l.quantity) * n(l.unit_price) * rate * n(l.tax_rate) / 100, 0)
    const landed = form.costs.reduce((s: number, c: any) => s + (c.in_base_currency ? n(c.amount) : n(c.amount) * rate), 0)
    return { fgoods, goods, tax, landed, inventory: goods + landed, payable: goods + tax }
  }, [form, foreign])

  const refresh = () => { qc.invalidateQueries({ queryKey: ['/purchases'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); qc.invalidateQueries({ queryKey: ['purchase-register'] }) }
  const create = useMutation({
    mutationFn: () => {
      const body: any = {
        supplier_id: Number(form.supplier_id), warehouse_id: Number(form.warehouse_id), invoice_date: form.invoice_date, due_date: form.due_date || null, note: form.note,
        currency: form.currency, exchange_rate: foreign ? n(form.exchange_rate) : 1, supplier_invoice_no: form.supplier_invoice_no.trim(),
        costs: form.costs.map((c: any) => ({ ...c, amount: n(c.amount) })),
        lines: form.lines.map((l: any) => ({ product_id: Number(l.product_id), quantity: n(l.quantity), unit_price: n(l.unit_price), tax_rate: n(l.tax_rate) })),
      }
      if (form.is_import) body.import_info = Object.fromEntries(Object.entries(form.import_info).map(([k, v]) => [k, v === '' && k.endsWith('_date') ? null : v]))
      return api('/purchases/invoices', { method: 'POST', body, idempotencyKey: uid() })
    },
    onSuccess: () => { refresh(); setOpen(false); toast.show(t('p_draft_created')) }, onError: (e: any) => toast.show(e.message, 'error'),
  })
  const post = useMutation({ mutationFn: (id: number) => api(`/purchases/invoices/${id}/post`, { method: 'POST', idempotencyKey: uid() }), onSuccess: (r: any) => { refresh(); setDetail(null); toast.show(t('p_posted')) }, onError: (e: any) => toast.show(e.message, 'error') })
  const cancelMut = useMutation({ mutationFn: () => api(`/purchases/invoices/${cancel.id}/cancel`, { method: 'POST', body: { reversal_date: rdate, reason }, idempotencyKey: uid() }), onSuccess: () => { refresh(); setCancel(null); setDetail(null); toast.show(t('p_cancelled')) }, onError: (e: any) => toast.show(e.message, 'error') })
  const view = async (id: number) => setDetail(await api(`/purchases/invoices/${id}`))

  const setLine = (i: number, k: string, v: any) => setForm({ ...form, lines: form.lines.map((l: any, j: number) => (j === i ? { ...l, [k]: v } : l)) })
  const setCost = (i: number, k: string, v: any) => setForm({ ...form, costs: form.costs.map((c: any, j: number) => (j === i ? { ...c, [k]: v } : c)) })
  const setInfo = (k: string, v: any) => setForm({ ...form, import_info: { ...form.import_info, [k]: v } })
  const pickSupplier = (id: string) => {
    const s = suppliers.data?.items?.find((x: any) => String(x.id) === id)
    const cur = s?.default_currency && s.default_currency !== form.currency ? s.default_currency : form.currency
    setForm({ ...form, supplier_id: id, currency: cur, exchange_rate: cur === base ? 1 : (cur !== form.currency ? '' : form.exchange_rate), is_import: form.is_import || s?.supplier_type === 'foreign', import_info: { ...form.import_info, origin_country: form.import_info.origin_country || s?.country || '' } })
  }
  const rateOk = !foreign || n(form.exchange_rate) > 0
  const importOk = !form.is_import || form.supplier_invoice_no.trim() !== ''
  const canSubmit = form.supplier_id && form.warehouse_id && rateOk && importOk && form.lines.every((l: any) => l.product_id && n(l.quantity) > 0 && n(l.unit_price) >= 0)

  const cols = [
    { key: 'number', label: '#', render: (r: any) => <span className="font-semibold">{r.number}{r.import_number && <span className="ms-2 rounded-full bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-800">{r.import_number}</span>}</span> },
    { key: 'supplier_name', label: t('supplier') }, { key: 'supplier_invoice_no', label: t('p_supplier_invoice') }, { key: 'invoice_date', label: t('date') },
    { key: 'currency', label: t('p_currency'), render: (r: any) => (r.currency && r.currency !== base ? <span className="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">{r.currency} × {num(r.exchange_rate)}</span> : <span className="text-slate-400">{base}</span>) },
    { key: 'total', label: t('total'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.total) },
    { key: 'open_amount', label: t('p_open'), className: 'text-end tabular-nums', headerClassName: 'text-end', render: (r: any) => fmt(r.open_amount) },
    { key: 'status', label: t('status'), render: (r: any) => <Badge value={r.status} /> },
    { key: '_a', label: t('actions'), render: (r: any) => (
      <div className="flex gap-1">
        <button type="button" onClick={() => view(r.id)} aria-label={`${t('p_view')} ${r.number}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-emerald-300"><Eye size={15} /></button>
        {r.status === 'draft' && hasPerm('purchases.post') && <button type="button" onClick={() => post.mutate(r.id)} disabled={post.isPending} aria-label={`${t('p_post')} ${r.number}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-emerald-700 hover:bg-emerald-50 focus-visible:ring-2 focus-visible:ring-emerald-300"><CheckCircle size={15} /></button>}
        {r.status === 'posted' && hasPerm('purchases.post') && <button type="button" onClick={() => { setCancel(r); setReason('') }} aria-label={`${t('cancel')} ${r.number}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-rose-700 hover:bg-rose-50 focus-visible:ring-2 focus-visible:ring-rose-300"><XCircle size={15} /></button>}
      </div>) },
  ]

  return (
    <div>
      <PageHeader title={t('purchase_invoices')} description={t('p_intro')}>
        {hasPerm('purchases.create') && <Button onClick={() => { setForm(blank()); setOpen(true) }}><Plus size={16} />{t('new_invoice')}</Button>}
      </PageHeader>
      <ErrorBox error={inv.error} />
      {inv.isLoading ? <Spinner /> : <Table columns={cols} rows={inv.data} />}

      <Modal open={open} onClose={() => setOpen(false)} title={t('new_invoice')} wide>
        <form onSubmit={(e) => { e.preventDefault(); if (canSubmit) create.mutate() }} className="space-y-4">
          <Section title={t('p_basic')}>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <Select label={t('supplier')} value={form.supplier_id} onChange={(e: any) => pickSupplier(e.target.value)} required>
                <option value="">—</option>{suppliers.data?.items?.map((s: any) => <option key={s.id} value={s.id}>{s.name}{s.supplier_type === 'foreign' ? ` · ${s.country || t('p_foreign')}` : ''}</option>)}
              </Select>
              <Select label={t('warehouse')} value={form.warehouse_id} onChange={(e: any) => setForm({ ...form, warehouse_id: e.target.value })} required><option value="">—</option>{wh.data?.filter((w: any) => w.is_active).map((w: any) => <option key={w.id} value={w.id}>{w.name}</option>)}</Select>
              <Input label={t('p_supplier_invoice')} value={form.supplier_invoice_no} onChange={(e: any) => setForm({ ...form, supplier_invoice_no: e.target.value })} required={form.is_import} />
              <Input label={t('date')} type="date" value={form.invoice_date} onChange={(e: any) => setForm({ ...form, invoice_date: e.target.value })} required />
              <Input label={t('p_due_date')} type="date" value={form.due_date} onChange={(e: any) => setForm({ ...form, due_date: e.target.value })} />
              <Select label={t('p_currency')} value={form.currency} onChange={(e: any) => setForm({ ...form, currency: e.target.value, exchange_rate: e.target.value === base ? 1 : (form.currency === base ? '' : form.exchange_rate) })}>{currencyOptions(lang, base).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</Select>
              {foreign && <Input label={`${t('p_rate')} (1 ${form.currency} = ? ${base})`} type="number" step="any" min="0" value={form.exchange_rate} onChange={(e: any) => setForm({ ...form, exchange_rate: e.target.value })} required />}
            </div>
            {supplier?.payment_terms_days > 0 && <p className="mt-3 text-xs text-slate-500">{t('p_terms_hint', { days: supplier.payment_terms_days })}</p>}
            <label className="mt-4 flex items-center gap-2.5 rounded-xl border border-slate-200 px-3.5 py-3 text-sm font-medium text-slate-700">
              <input type="checkbox" checked={form.is_import} onChange={(e) => setForm({ ...form, is_import: e.target.checked })} className="h-4 w-4 accent-emerald-700" />{t('p_is_import')}
            </label>
          </Section>

          {form.is_import && (
            <Section title={t('p_import_details')}>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {([['origin_country', 'p_origin'], ['shipping_country', 'p_ship_country'], ['loading_port', 'p_port_load'], ['discharge_port', 'p_port_dis'], ['shipping_company', 'p_ship_co'], ['bill_of_lading', 'p_bl'], ['container_no', 'p_container'], ['customs_declaration_no', 'p_customs_no']] as const).map(([k, label]) => <Input key={k} label={t(label)} value={form.import_info[k]} onChange={(e: any) => setInfo(k, e.target.value)} />)}
                <Input label={t('p_ship_date')} type="date" value={form.import_info.shipping_date} onChange={(e: any) => setInfo('shipping_date', e.target.value)} />
                <Input label={t('p_arrival_date')} type="date" value={form.import_info.arrival_date} onChange={(e: any) => setInfo('arrival_date', e.target.value)} />
              </div>
            </Section>)}

          <Section title={t('p_items')} aside={<span className="text-xs font-medium text-slate-500">{t('p_prices_in')} {form.currency}</span>}>
            <div className="space-y-3">
              {form.lines.map((l: any, i: number) => (
                <div key={i} className="grid items-end gap-3 rounded-xl bg-slate-50/70 p-3 sm:grid-cols-[2fr_1fr_1fr_0.8fr_auto]">
                  <Select label={t('product')} value={l.product_id} onChange={(e: any) => { const p = products.data?.items?.find((x: any) => String(x.id) === e.target.value); setForm({ ...form, lines: form.lines.map((x: any, j: number) => (j === i ? { ...x, product_id: e.target.value, unit_price: x.unit_price || (p && !foreign ? p.purchase_cost : x.unit_price), tax_rate: p ? p.tax_rate : x.tax_rate } : x)) }) }} required><option value="">—</option>{products.data?.items?.filter((p: any) => p.is_active).map((p: any) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}</Select>
                  <Input label={t('quantity')} type="number" step="any" min="0" value={l.quantity} onChange={(e: any) => setLine(i, 'quantity', e.target.value)} required />
                  <Input label={`${t('p_unit_price')} (${form.currency})`} type="number" step="any" min="0" value={l.unit_price} onChange={(e: any) => setLine(i, 'unit_price', e.target.value)} required />
                  <Input label={t('tax_rate')} type="number" step="any" min="0" value={l.tax_rate} onChange={(e: any) => setLine(i, 'tax_rate', e.target.value)} />
                  <button type="button" disabled={form.lines.length === 1} onClick={() => setForm({ ...form, lines: form.lines.filter((_: any, j: number) => j !== i) })} aria-label={t('p_remove_line')} className="mb-0.5 flex h-10 w-10 items-center justify-center rounded-xl text-slate-500 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-30 focus-visible:ring-2 focus-visible:ring-rose-300"><Trash2 size={16} /></button>
                </div>))}
              <Button type="button" variant="secondary" onClick={() => setForm({ ...form, lines: [...form.lines, emptyLine()] })}><Plus size={15} />{t('p_add_line')}</Button>
            </div>
          </Section>

          <Section title={t('p_landed')} aside={<span className="text-xs font-medium text-slate-500">{t('p_landed_hint')}</span>}>
            <div className="space-y-3">
              {form.costs.map((c: any, i: number) => (
                <div key={i} className="grid items-end gap-3 rounded-xl bg-slate-50/70 p-3 sm:grid-cols-[1fr_1.2fr_1fr_1fr_auto]">
                  <Select label={t('p_cost_type')} value={c.cost_type} onChange={(e: any) => setCost(i, 'cost_type', e.target.value)}>{COST_TYPES.map((x) => <option key={x} value={x}>{t(`p_ct_${x}`)}</option>)}</Select>
                  <Input label={t('description')} value={c.description} onChange={(e: any) => setCost(i, 'description', e.target.value)} />
                  <Input label={`${t('amount')} (${c.in_base_currency ? base : form.currency})`} type="number" step="any" min="0" value={c.amount} onChange={(e: any) => setCost(i, 'amount', e.target.value)} />
                  <Select label={t('p_paid_from')} value={c.paid_from} onChange={(e: any) => setCost(i, 'paid_from', e.target.value)}>{PAID_FROM.map((x) => <option key={x} value={x}>{t(`p_pf_${x}`)}</option>)}</Select>
                  <button type="button" onClick={() => setForm({ ...form, costs: form.costs.filter((_: any, j: number) => j !== i) })} aria-label={t('p_remove_cost')} className="mb-0.5 flex h-10 w-10 items-center justify-center rounded-xl text-slate-500 hover:bg-rose-50 hover:text-rose-700 focus-visible:ring-2 focus-visible:ring-rose-300"><Trash2 size={16} /></button>
                  {foreign && <label className="flex items-center gap-2 text-xs text-slate-600 sm:col-span-5"><input type="checkbox" checked={c.in_base_currency} onChange={(e) => setCost(i, 'in_base_currency', e.target.checked)} className="h-3.5 w-3.5 accent-emerald-700" />{t('p_cost_in_base', { currency: base })}</label>}
                </div>))}
              <Button type="button" variant="secondary" onClick={() => setForm({ ...form, costs: [...form.costs, emptyCost()] })}><Plus size={15} />{t('p_add_cost')}</Button>
            </div>
          </Section>

          <Textarea label={t('note')} value={form.note} onChange={(e: any) => setForm({ ...form, note: e.target.value })} />

          <dl className="grid gap-x-6 gap-y-2 rounded-2xl bg-slate-900 p-4 text-sm text-slate-200 sm:grid-cols-2" aria-label={t('p_summary')}>
            {foreign && <div className="flex justify-between"><dt>{t('p_goods_foreign')}</dt><dd className="font-semibold tabular-nums" dir="ltr">{fmt(totals.fgoods, form.currency)}</dd></div>}
            <div className="flex justify-between"><dt>{t('p_goods')} ({base})</dt><dd className="font-semibold tabular-nums" dir="ltr">{fmt(totals.goods)}</dd></div>
            <div className="flex justify-between"><dt>{t('p_landed_total')}</dt><dd className="font-semibold tabular-nums" dir="ltr">{fmt(totals.landed)}</dd></div>
            <div className="flex justify-between"><dt>{t('tax_total')}</dt><dd className="font-semibold tabular-nums" dir="ltr">{fmt(totals.tax)}</dd></div>
            <div className="flex justify-between border-t border-slate-700 pt-2"><dt>{t('p_inventory_cost')}</dt><dd className="font-bold tabular-nums text-white" dir="ltr">{fmt(totals.inventory)}</dd></div>
            <div className="flex justify-between border-t border-slate-700 pt-2"><dt>{t('p_payable')}</dt><dd className="font-bold tabular-nums text-white" dir="ltr">{fmt(totals.payable)}</dd></div>
          </dl>
          {!importOk && <p role="alert" className="text-xs font-medium text-rose-700">{t('p_import_needs_ref')}</p>}
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t('cancel')}</Button>
            <Button disabled={create.isPending || !canSubmit}>{t('save')}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={!!detail} onClose={() => setDetail(null)} title={detail ? `${detail.number}${detail.import_number ? ' · ' + detail.import_number : ''}` : ''} wide>
        {detail && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <Fact label={t('status')}><Badge value={detail.status} /></Fact><Fact label={t('supplier')}>{detail.supplier_name}{detail.supplier_country ? ` · ${detail.supplier_country}` : ''}</Fact>
              <Fact label={t('p_supplier_invoice')}>{detail.supplier_invoice_no}</Fact><Fact label={t('date')}>{detail.invoice_date}</Fact>
              {detail.currency && detail.currency !== base && <Fact label={t('p_currency')}>{detail.currency} × {num(detail.exchange_rate)}</Fact>}
              {detail.currency && detail.currency !== base && <Fact label={t('p_goods_foreign')}>{fmt(detail.foreign_subtotal, detail.currency)}</Fact>}
              <Fact label={t('p_goods')}>{fmt(detail.subtotal)}</Fact><Fact label={t('p_landed_total')}>{fmt(detail.landed_cost_total)}</Fact>
              <Fact label={t('total')}>{fmt(detail.total)}</Fact><Fact label={t('p_open')}>{fmt(Math.max(0, n(detail.total) - n(detail.paid_amount) - n(detail.returned_amount)))}</Fact>
            </div>
            {detail.is_import && (
              <Section title={t('p_import_details')}>
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <Fact label={t('p_origin')}>{detail.origin_country}</Fact><Fact label={t('p_ship_country')}>{detail.shipping_country}</Fact><Fact label={t('p_port_load')}>{detail.loading_port}</Fact><Fact label={t('p_port_dis')}>{detail.discharge_port}</Fact>
                  <Fact label={t('p_ship_co')}>{detail.shipping_company}</Fact><Fact label={t('p_bl')}>{detail.bill_of_lading}</Fact><Fact label={t('p_container')}>{detail.container_no}</Fact><Fact label={t('p_customs_no')}>{detail.customs_declaration_no}</Fact>
                  <Fact label={t('p_ship_date')}>{detail.shipping_date}</Fact><Fact label={t('p_arrival_date')}>{detail.arrival_date}</Fact>
                </div>
              </Section>)}
            <Table rows={detail.lines} columns={[{ key: 'product_name_snapshot', label: t('product') }, { key: 'quantity', label: t('quantity'), render: (r: any) => num(r.quantity) },
              ...(detail.currency && detail.currency !== base ? [{ key: 'foreign_unit_price', label: `${t('p_unit_price')} (${detail.currency})`, render: (r: any) => fmt(r.foreign_unit_price, detail.currency) }] : []),
              { key: 'unit_price', label: `${t('p_unit_price')} (${base})`, render: (r: any) => fmt(r.unit_price) }, { key: 'landed_cost', label: t('p_landed_share'), render: (r: any) => fmt(r.landed_cost) }, { key: 'total_amount', label: t('total'), render: (r: any) => fmt(r.total_amount) }]} />
            {detail.costs?.length > 0 && <Table rows={detail.costs} columns={[{ key: 'cost_type', label: t('p_cost_type'), render: (r: any) => t(`p_ct_${r.cost_type}`) }, { key: 'description', label: t('description') }, { key: 'amount_original', label: t('amount'), render: (r: any) => fmt(r.amount_original, r.in_base_currency ? base : detail.currency || base) }, { key: 'amount_base', label: `${t('amount')} (${base})`, render: (r: any) => fmt(r.amount_base) }, { key: 'paid_from', label: t('p_paid_from'), render: (r: any) => t(`p_pf_${r.paid_from}`) }]} />}
            <Attachments ownerType="purchase_invoice" ownerId={detail.id} canWrite={hasPerm('purchases.create')} />
            <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
              {detail.status === 'draft' && hasPerm('purchases.post') && <Button onClick={() => post.mutate(detail.id)} disabled={post.isPending}><CheckCircle size={16} />{t('p_post')}</Button>}
            </div>
          </div>)}
      </Modal>

      <Modal open={!!cancel} onClose={() => setCancel(null)} title={t('cancel')}>
        <div className="space-y-4">
          <Input label={t('date')} type="date" value={rdate} onChange={(e: any) => setRdate(e.target.value)} />
          <Textarea label={t('reason')} value={reason} onChange={(e: any) => setReason(e.target.value)} required />
          <Button variant="danger" onClick={() => cancelMut.mutate()} disabled={cancelMut.isPending || !reason}>{t('confirm')}</Button>
        </div>
      </Modal>
      {toast.node}
    </div>
  )
}
