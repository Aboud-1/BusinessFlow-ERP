import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Search } from 'lucide-react'
import { Button, ErrorBox, Input, Modal, PageHeader, Select, Spinner, Table, useToast } from './ui'
import { api, uid } from '../lib/api'
import { useI18n } from '../lib/i18n'

export default function CrudPage({ title, endpoint, fields, columns, canWrite = true, transform }: any) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const toast = useToast()
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [form, setForm] = useState<any>({})

  const { data, isLoading, error } = useQuery({
    queryKey: [endpoint, query],
    queryFn: () => api(`${endpoint}?q=${encodeURIComponent(query)}&page_size=100`),
  })
  const items = Array.isArray(data) ? data : data?.items || []

  const mutation = useMutation({
    mutationFn: (body: any) => api(editing ? `${endpoint}/${editing.id}` : endpoint, {
      method: editing ? 'PATCH' : 'POST',
      body,
      idempotencyKey: uid(),
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [endpoint] })
      setOpen(false)
      toast.show(t('savedSuccessfully'))
    },
    onError: (caught: any) => toast.show(caught.message, 'error'),
  })

  const start = (row?: any) => {
    setEditing(row || null)
    const nextForm: any = {}
    fields.forEach((field: any) => {
      nextForm[field.name] = row ? row[field.name] : field.default ?? (field.type === 'checkbox' ? true : '')
    })
    setForm(nextForm)
    setOpen(true)
  }

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const body: any = {}
    fields.forEach((field: any) => {
      let value = form[field.name]
      if (field.type === 'number') value = Number(value || 0)
      if (field.type === 'checkbox') value = Boolean(value)
      if (value === '' && field.optional) value = null
      body[field.name] = value
    })
    mutation.mutate(transform ? transform(body) : body)
  }

  const tableColumns = [
    ...columns,
    {
      key: '_actions',
      label: t('actions'),
      render: (row: any) => canWrite ? (
        <button
          type="button"
          onClick={() => start(row)}
          className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 transition hover:bg-emerald-50 hover:text-emerald-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300"
          aria-label={`${t('edit')} ${row.name || row.code || ''}`}
        >
          <Pencil size={15} />
        </button>
      ) : null,
    },
  ]

  return (
    <div>
      <PageHeader title={title}>
        {canWrite && <Button onClick={() => start()}><Plus size={16} />{t('create')}</Button>}
      </PageHeader>

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <label className="flex min-h-11 w-full max-w-md items-center gap-2.5 rounded-xl border border-slate-200 bg-white px-3.5 text-slate-400 shadow-sm shadow-slate-900/[0.02] transition focus-within:border-emerald-400 focus-within:ring-4 focus-within:ring-emerald-500/10">
          <Search size={17} className="shrink-0" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t('search')}
            aria-label={t('search')}
            className="w-full bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-400"
          />
        </label>
        <span className="text-xs font-medium text-slate-400">{items.length} {t('records')}</span>
      </div>

      <ErrorBox error={error} />
      {isLoading ? <Spinner /> : <Table columns={tableColumns} rows={items} />}

      <Modal open={open} onClose={() => setOpen(false)} title={editing ? t('edit') : t('create')}>
        <form onSubmit={submit} className="space-y-4">
          {fields.map((field: any) => field.type === 'checkbox' ? (
            <label key={field.name} className="flex items-center gap-2.5 rounded-xl border border-slate-200 px-3.5 py-3 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={Boolean(form[field.name])}
                onChange={(event) => setForm({ ...form, [field.name]: event.target.checked })}
                className="h-4 w-4 rounded border-slate-300 accent-emerald-700 focus:ring-emerald-500"
              />
              {field.label}
            </label>
          ) : field.type === 'select' ? (
            <Select
              key={field.name}
              label={field.label}
              value={form[field.name] ?? ''}
              onChange={(event) => setForm({ ...form, [field.name]: event.target.value })}
              required={field.required}
            >
              <option value="">—</option>
              {field.options?.map((option: any) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </Select>
          ) : (
            <Input
              key={field.name}
              label={field.label}
              type={field.type || 'text'}
              step={field.type === 'number' ? 'any' : undefined}
              value={form[field.name] ?? ''}
              onChange={(event) => setForm({ ...form, [field.name]: event.target.value })}
              required={field.required}
            />
          ))}
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t('cancel')}</Button>
            <Button disabled={mutation.isPending}>{t('save')}</Button>
          </div>
        </form>
      </Modal>
      {toast.node}
    </div>
  )
}
