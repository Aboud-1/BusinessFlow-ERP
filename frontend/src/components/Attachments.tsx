import { useRef } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Paperclip, Trash2, Upload } from 'lucide-react'
import { api, apiBlob } from '../lib/api'
import { useI18n } from '../lib/i18n'
import { useAuth } from '../lib/auth'
import { Button, useToast } from './ui'

const MAX = 3 * 1024 * 1024
const TYPES = ['application/pdf', 'image/png', 'image/jpeg']
const kb = (n: number) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`)

/** Supporting documents (supplier invoice scan, bill of lading, customs declaration…) attached to a document. */
export default function Attachments({ ownerType, ownerId, canWrite = true }: { ownerType: string; ownerId: number; canWrite?: boolean }) {
  const { t } = useI18n(); const { hasPerm } = useAuth(); const qc = useQueryClient(); const toast = useToast(); const input = useRef<HTMLInputElement>(null)
  const key = ['attachments', ownerType, ownerId]
  const list = useQuery({ queryKey: key, queryFn: () => api(`/attachments?owner_type=${ownerType}&owner_id=${ownerId}`) })
  const upload = useMutation({
    mutationFn: async (file: File) => {
      if (!TYPES.includes(file.type)) throw new Error(t('a_type'))
      if (file.size > MAX) throw new Error(t('a_size'))
      const buf = new Uint8Array(await file.arrayBuffer()); let bin = ''
      for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000))
      return api('/attachments', { method: 'POST', body: { owner_type: ownerType, owner_id: ownerId, filename: file.name, content_type: file.type, data_base64: btoa(bin) } })
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: key }); toast.show(t('a_uploaded')) },
    onError: (e: any) => toast.show(e.message, 'error'),
  })
  const remove = useMutation({ mutationFn: (id: number) => api(`/attachments/${id}`, { method: 'DELETE' }), onSuccess: () => qc.invalidateQueries({ queryKey: key }), onError: (e: any) => toast.show(e.message, 'error') })
  const download = async (a: any) => {
    try { const url = URL.createObjectURL(await apiBlob(`/attachments/${a.id}/download`)); const el = document.createElement('a'); el.href = url; el.download = a.filename; el.click(); URL.revokeObjectURL(url) }
    catch (e: any) { toast.show(e.message, 'error') }
  }
  const items: any[] = Array.isArray(list.data) ? list.data : []
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4" aria-label={t('a_title')}>
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900"><Paperclip size={15} />{t('a_title')} <span className="text-xs font-medium text-slate-500">({items.length})</span></h3>
        {canWrite && <>
          <input ref={input} type="file" accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg" className="sr-only" aria-label={t('a_choose')} onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f); e.target.value = '' }} />
          <Button type="button" variant="secondary" disabled={upload.isPending} onClick={() => input.current?.click()}><Upload size={15} />{t('a_add')}</Button>
        </>}
      </div>
      {items.length === 0 ? <p className="rounded-xl border border-dashed border-slate-200 px-4 py-5 text-center text-xs text-slate-500">{t('a_empty')}</p> : (
        <ul className="divide-y divide-slate-100">
          {items.map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
              <span className="min-w-0 truncate font-medium text-slate-700" dir="auto">{a.filename}<span className="ms-2 text-xs font-normal text-slate-500">{kb(a.size)}</span></span>
              <span className="flex shrink-0 gap-1">
                <button type="button" onClick={() => download(a)} aria-label={`${t('a_download')} ${a.filename}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-emerald-50 hover:text-emerald-700 focus-visible:ring-2 focus-visible:ring-emerald-300"><Download size={15} /></button>
                {hasPerm('attachments.delete') && <button type="button" onClick={() => remove.mutate(a.id)} aria-label={`${t('a_delete')} ${a.filename}`} className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700 focus-visible:ring-2 focus-visible:ring-rose-300"><Trash2 size={15} /></button>}
              </span>
            </li>
          ))}
        </ul>)}
      {toast.node}
    </section>
  )
}
