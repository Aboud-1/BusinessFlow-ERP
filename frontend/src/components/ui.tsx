import React, { useEffect, useId } from 'react'
import { AlertCircle, CheckCircle2, Loader2, PackageOpen, X } from 'lucide-react'
import { useI18n } from '../lib/i18n'
import { Sparkline } from './charts'

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost'
}

export function Button({ children, variant = 'primary', className = '', type, ...props }: ButtonProps) {
  const variants = {
    primary: 'border border-emerald-700 bg-emerald-700 text-white shadow-sm shadow-emerald-900/10 hover:border-emerald-800 hover:bg-emerald-800 focus-visible:ring-emerald-300',
    secondary: 'border border-slate-200 bg-white text-slate-700 shadow-sm hover:border-slate-300 hover:bg-slate-50 focus-visible:ring-slate-300',
    danger: 'border border-rose-700 bg-rose-700 text-white shadow-sm hover:border-rose-800 hover:bg-rose-800 focus-visible:ring-rose-300',
    ghost: 'border border-transparent bg-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-900 focus-visible:ring-slate-300',
  }
  return (
    <button
      type={type}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition duration-150 focus-visible:outline-none focus-visible:ring-4 disabled:pointer-events-none disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}

type LabeledInputProps = React.InputHTMLAttributes<HTMLInputElement> & {
  label?: string
  className?: string
  inputClassName?: string
  trailing?: React.ReactNode
}

export function Input({ label, className = '', inputClassName = '', trailing, id, ...props }: LabeledInputProps) {
  const generatedId = useId()
  const inputId = id || generatedId
  return (
    <label htmlFor={inputId} className={`block min-w-0 text-sm ${className}`}>
      {label && <span className="mb-1.5 block font-medium text-slate-700">{label}</span>}
      <span className="relative block">
        <input
          id={inputId}
          className={`min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm shadow-slate-900/[0.02] outline-none transition placeholder:text-slate-400 hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/10 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500 ${trailing ? 'pe-11' : ''} ${inputClassName}`}
          {...props}
        />
        {trailing && <span className="absolute inset-y-0 end-2 flex items-center">{trailing}</span>}
      </span>
    </label>
  )
}

type LabeledSelectProps = React.SelectHTMLAttributes<HTMLSelectElement> & {
  label?: string
  className?: string
  selectClassName?: string
}

export function Select({ label, className = '', selectClassName = '', id, children, ...props }: LabeledSelectProps) {
  const generatedId = useId()
  const selectId = id || generatedId
  return (
    <label htmlFor={selectId} className={`block min-w-0 text-sm ${className}`}>
      {label && <span className="mb-1.5 block font-medium text-slate-700">{label}</span>}
      <select
        id={selectId}
        className={`min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm shadow-slate-900/[0.02] outline-none transition hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/10 disabled:cursor-not-allowed disabled:bg-slate-50 ${selectClassName}`}
        {...props}
      >
        {children}
      </select>
    </label>
  )
}

type LabeledTextareaProps = React.TextareaHTMLAttributes<HTMLTextAreaElement> & {
  label?: string
  className?: string
  textareaClassName?: string
}

export function Textarea({ label, className = '', textareaClassName = '', id, ...props }: LabeledTextareaProps) {
  const generatedId = useId()
  const textareaId = id || generatedId
  return (
    <label htmlFor={textareaId} className={`block min-w-0 text-sm ${className}`}>
      {label && <span className="mb-1.5 block font-medium text-slate-700">{label}</span>}
      <textarea
        id={textareaId}
        className={`min-h-24 w-full resize-y rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm shadow-slate-900/[0.02] outline-none transition placeholder:text-slate-400 hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/10 disabled:cursor-not-allowed disabled:bg-slate-50 ${textareaClassName}`}
        {...props}
      />
    </label>
  )
}

export function Modal({ open, onClose, title, children, wide = false }: any) {
  const { t } = useI18n()
  const titleId = useId()
  useEffect(() => {
    if (!open) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, onClose])

  if (!open) return null
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-3 backdrop-blur-[3px] sm:p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose?.()
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={`max-h-[92vh] w-full ${wide ? 'max-w-5xl' : 'max-w-xl'} overflow-y-auto rounded-2xl border border-white/70 bg-white shadow-2xl shadow-slate-950/20 outline-none sm:rounded-3xl`}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between gap-4 border-b border-slate-100 bg-white/95 px-5 py-4 backdrop-blur sm:px-6">
          <h3 id={titleId} className="text-base font-semibold tracking-tight text-slate-900 sm:text-lg">{title}</h3>
          <button
            type="button"
            aria-label={t('close')}
            onClick={onClose}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300"
          >
            <X size={18} />
          </button>
        </div>
        <div className="p-5 sm:p-6">{children}</div>
      </section>
    </div>
  )
}

const badgeStyles: Record<string, string> = {
  posted: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  open: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  active: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  true: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  draft: 'border-amber-200 bg-amber-50 text-amber-800',
  accrued: 'border-amber-200 bg-amber-50 text-amber-800',
  cancelled: 'border-rose-200 bg-rose-50 text-rose-800',
  reversed: 'border-slate-200 bg-slate-100 text-slate-700',
  closed: 'border-slate-200 bg-slate-100 text-slate-700',
  inactive: 'border-slate-200 bg-slate-100 text-slate-600',
  false: 'border-slate-200 bg-slate-100 text-slate-600',
}

export function Badge({ value }: any) {
  const { t } = useI18n()
  const key = String(value)
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-1 text-[11px] font-semibold leading-none ${badgeStyles[key] || 'border-slate-200 bg-slate-50 text-slate-600'}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-60" />
      {t(key) || key}
    </span>
  )
}

const cardTones: Record<string, { icon: string; mark: string; hex: string }> = {
  brand: { icon: 'bg-emerald-50 text-emerald-700 ring-emerald-100', mark: 'bg-emerald-500', hex: '#059669' },
  emerald: { icon: 'bg-emerald-50 text-emerald-700 ring-emerald-100', mark: 'bg-emerald-500', hex: '#059669' },
  teal: { icon: 'bg-teal-50 text-teal-700 ring-teal-100', mark: 'bg-teal-500', hex: '#0f766e' },
  blue: { icon: 'bg-blue-50 text-blue-700 ring-blue-100', mark: 'bg-blue-500', hex: '#2563eb' },
  violet: { icon: 'bg-violet-50 text-violet-700 ring-violet-100', mark: 'bg-violet-500', hex: '#7c3aed' },
  amber: { icon: 'bg-amber-50 text-amber-700 ring-amber-100', mark: 'bg-amber-500', hex: '#d97706' },
  rose: { icon: 'bg-rose-50 text-rose-700 ring-rose-100', mark: 'bg-rose-500', hex: '#e11d48' },
  slate: { icon: 'bg-slate-100 text-slate-700 ring-slate-200', mark: 'bg-slate-500', hex: '#64748b' },
}

export function Card({ title, value, icon: Icon, color = 'brand', detail, spark }: any) {
  const tone = cardTones[color] || cardTones.brand
  return (
    <article className="relative min-w-0 overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm shadow-slate-900/[0.025] transition duration-200 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md sm:p-5">
      <div className={`absolute inset-y-0 start-0 w-1 ${tone.mark}`} />
      <div className="flex min-w-0 items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className="text-[13px] font-medium leading-5 text-slate-600">{title}</p>
          <p className="mt-2 break-words text-[22px] font-bold leading-tight tracking-tight text-slate-900 sm:text-[25px]">{value}</p>
          {detail && <p className="mt-2 text-xs text-slate-500">{detail}</p>}
          {Array.isArray(spark) && spark.length > 1 && <div className="mt-3"><Sparkline values={spark} color={tone.hex} /></div>}
        </div>
        {Icon && (
          <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ring-1 ring-inset ${tone.icon}`}>
            <Icon size={20} strokeWidth={1.9} />
          </div>
        )}
      </div>
    </article>
  )
}

export function Table({ columns = [], rows = [], empty }: any) {
  const { t } = useI18n()
  const safeRows = Array.isArray(rows) ? rows : []
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm shadow-slate-900/[0.02]">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-100 text-sm">
          <thead className="bg-slate-50/90">
            <tr>
              {columns.map((column: any) => (
                <th key={column.key} scope="col" className={`whitespace-nowrap px-4 py-3.5 text-start text-xs font-semibold text-slate-600 ${column.headerClassName || ''}`}>
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {safeRows.length ? safeRows.map((row: any, index: number) => (
              <tr key={row?.id ?? index} className="transition-colors hover:bg-slate-50/80">
                {columns.map((column: any) => (
                  <td key={column.key} className={`whitespace-nowrap px-4 py-3.5 text-[13px] text-slate-700 ${column.className || ''}`}>
                    {column.render ? column.render(row) : row?.[column.key] ?? <span className="text-slate-300">—</span>}
                  </td>
                ))}
              </tr>
            )) : (
              <tr>
                <td colSpan={Math.max(columns.length, 1)} className="px-4 py-14 text-center">
                  <div className="mx-auto flex max-w-xs flex-col items-center">
                    <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
                      <PackageOpen size={20} />
                    </span>
                    <span className="text-sm font-semibold text-slate-600">{empty || t('empty')}</span>
                    <span className="mt-1 text-xs text-slate-400">{t('noRowsHint')}</span>
                  </div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function PageHeader({ title, description, children }: any) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 sm:mb-7">
      <div className="min-w-0">
        <h1 className="text-[25px] font-bold tracking-tight text-slate-950 sm:text-[30px]">{title}</h1>
        {description && <p className="mt-1.5 max-w-3xl text-sm leading-6 text-slate-500">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  )
}

export function Spinner() {
  const { t } = useI18n()
  return (
    <div role="status" className="flex min-h-48 items-center justify-center gap-3 text-sm font-medium text-slate-500">
      <Loader2 className="animate-spin text-emerald-600" size={20} />
      <span>{t('loading')}</span>
    </div>
  )
}

export function ErrorBox({ error }: any) {
  if (!error) return null
  const message = String(error?.message || error)
  return (
    <div role="alert" className="mb-5 flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3.5 text-sm text-rose-800">
      <AlertCircle size={18} className="mt-0.5 shrink-0" />
      <span className="leading-6">{message}</span>
    </div>
  )
}

export function Tabs({ tabs, active, onChange }: any) {
  return (
    <div role="tablist" className="mb-5 flex flex-wrap gap-1 rounded-2xl border border-slate-200/80 bg-white p-1.5 shadow-sm shadow-slate-900/[0.02]">
      {tabs.map((tab: any) => (
        <button
          key={tab.key}
          role="tab"
          aria-selected={active === tab.key}
          onClick={() => onChange(tab.key)}
          className={`min-h-10 rounded-xl px-4 py-2 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 ${
            active === tab.key
              ? 'bg-emerald-700 text-white shadow-sm shadow-emerald-900/15'
              : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}

export function useToast() {
  const [toast, setToast] = React.useState<{ msg: string; type: string } | null>(null)
  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 3500)
    return () => window.clearTimeout(timer)
  }, [toast])

  const show = (msg: string, type = 'success') => setToast({ msg, type })
  const node = toast ? (
    <div role="status" className={`fixed bottom-5 start-5 z-[60] flex max-w-[calc(100vw-2.5rem)] items-center gap-2.5 rounded-2xl px-4 py-3 text-sm font-medium text-white shadow-xl shadow-slate-900/15 ${toast.type === 'error' ? 'bg-rose-700' : 'bg-emerald-700'}`}>
      {toast.type === 'error' ? <AlertCircle size={17} /> : <CheckCircle2 size={17} />}
      <span>{toast.msg}</span>
      <button type="button" aria-label="Dismiss" onClick={() => setToast(null)} className="ms-1 rounded-lg p-1 text-white/70 hover:bg-white/10 hover:text-white">
        <X size={15} />
      </button>
    </div>
  ) : null
  return { show, node }
}
