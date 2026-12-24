import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { PackagePlus, Plus, Trash2 } from 'lucide-react'
import { api, fmt, today, uid } from '../lib/api'
import { useI18n } from '../lib/i18n'
import { Button, ErrorBox, Input, Modal, Select, useToast } from './ui'

const n = (v: any) => Number(v || 0)
const blankLine = () => ({ product_id: '', quantity: 1, unit_cost: 0 })

/** Opening inventory document: Dr Inventory / Cr Opening Balance Equity. The server refuses items that already have stock history. */
export default function OpeningStock() {
  const { t } = useI18n(); const qc = useQueryClient(); const toast = useToast()
  const [open, setOpen] = useState(false); const [form, setForm] = useState<any>({ warehouse_id: '', entry_date: today(), reference: '', lines: [blankLine()] })
  const products = useQuery({ queryKey: ['products-all'], queryFn: () => api('/products?page_size=200'), enabled: open })
  const wh = useQuery({ queryKey: ['warehouses'], queryFn: () => api('/warehouses'), enabled: open })
  const total = form.lines.reduce((s: number, l: any) => s + n(l.quantity) * n(l.unit_cost), 0)
  const save = useMutation({
    mutationFn: () => api('/inventory/opening-stock', { method: 'POST', idempotencyKey: uid(), body: { warehouse_id: Number(form.warehouse_id), entry_date: form.entry_date, reference: form.reference, lines: form.lines.map((l: any) => ({ product_id: Number(l.product_id), quantity: n(l.quantity), unit_cost: n(l.unit_cost) })) } }),
    onSuccess: (r: any) => { ['inv-bal', 'inv-mov', 'dashboard'].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); setOpen(false); toast.show(`${t('o_saved')} ${r.reference}`) },
    onError: (e: any) => toast.show(e.message, 'error'),
  })
  const setLine = (i: number, k: string, v: any) => setForm({ ...form, lines: form.lines.map((l: any, j: number) => (j === i ? { ...l, [k]: v } : l)) })
  const valid = form.warehouse_id && total > 0 && form.lines.every((l: any) => l.product_id && n(l.quantity) > 0 && n(l.unit_cost) >= 0)
  return (
    <>
      <Button variant="secondary" onClick={() => { setForm({ warehouse_id: '', entry_date: today(), reference: '', lines: [blankLine()] }); setOpen(true) }}><PackagePlus size={16} />{t('o_title')}</Button>
      <Modal open={open} onClose={() => setOpen(false)} title={t('o_title')} wide>
        <form onSubmit={(e) => { e.preventDefault(); if (valid) save.mutate() }} className="space-y-4">
          <p className="rounded-xl bg-sky-50 px-3.5 py-3 text-xs leading-5 text-sky-900">{t('o_hint')}</p>
          <div className="grid gap-4 sm:grid-cols-3">
            <Select label={t('warehouse')} value={form.warehouse_id} onChange={(e: any) => setForm({ ...form, warehouse_id: e.target.value })} required><option value="">—</option>{wh.data?.filter((w: any) => w.is_active).map((w: any) => <option key={w.id} value={w.id}>{w.name}</option>)}</Select>
            <Input label={t('o_date')} type="date" value={form.entry_date} onChange={(e: any) => setForm({ ...form, entry_date: e.target.value })} required />
            <Input label={t('o_reference')} value={form.reference} onChange={(e: any) => setForm({ ...form, reference: e.target.value })} />
          </div>
          <div className="space-y-3">
            {form.lines.map((l: any, i: number) => (
              <div key={i} className="grid items-end gap-3 rounded-xl bg-slate-50/70 p-3 sm:grid-cols-[2fr_1fr_1fr_auto]">
                <Select label={t('product')} value={l.product_id} onChange={(e: any) => setLine(i, 'product_id', e.target.value)} required><option value="">—</option>{products.data?.items?.filter((p: any) => p.is_active).map((p: any) => <option key={p.id} value={p.id}>{p.sku} · {p.name}</option>)}</Select>
                <Input label={t('quantity')} type="number" step="any" min="0" value={l.quantity} onChange={(e: any) => setLine(i, 'quantity', e.target.value)} required />
                <Input label={t('cost')} type="number" step="any" min="0" value={l.unit_cost} onChange={(e: any) => setLine(i, 'unit_cost', e.target.value)} required />
                <button type="button" disabled={form.lines.length === 1} onClick={() => setForm({ ...form, lines: form.lines.filter((_: any, j: number) => j !== i) })} aria-label={t('p_remove_line')} className="mb-0.5 flex h-10 w-10 items-center justify-center rounded-xl text-slate-500 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-30 focus-visible:ring-2 focus-visible:ring-rose-300"><Trash2 size={16} /></button>
              </div>))}
            <Button type="button" variant="secondary" onClick={() => setForm({ ...form, lines: [...form.lines, blankLine()] })}><Plus size={15} />{t('p_add_line')}</Button>
          </div>
          <div className="flex items-center justify-between rounded-2xl bg-slate-900 px-4 py-3 text-sm text-slate-200"><span>{t('o_total')}</span><span className="font-bold tabular-nums text-white" dir="ltr">{fmt(total)}</span></div>
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4"><Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t('cancel')}</Button><Button disabled={save.isPending || !valid}>{t('save')}</Button></div>
        </form>
      </Modal>
      {toast.node}
    </>
  )
}
