import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Eye, EyeOff, Layers3, LockKeyhole, PackageCheck, ReceiptText, Sparkles } from 'lucide-react'
import { Button, ErrorBox, Input } from '../components/ui'
import { useAuth } from '../lib/auth'
import { useI18n } from '../lib/i18n'

export default function Login() {
  const { login } = useAuth()
  const { t, dir, lang, setLang } = useI18n()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<any>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await login(email, password)
      navigate('/')
    } catch (caught) {
      setError(caught)
    } finally {
      setBusy(false)
    }
  }

  const features = [
    { icon: ReceiptText, title: t('benefitFinance'), description: t('benefitFinanceDesc') },
    { icon: PackageCheck, title: t('benefitInventory'), description: t('benefitInventoryDesc') },
    { icon: Layers3, title: t('benefitOperations'), description: t('benefitOperationsDesc') },
  ]

  return (
    <div dir={dir} className="min-h-screen bg-white text-slate-900 lg:grid lg:grid-cols-[1.04fr_0.96fr]">
      <section className="relative hidden min-h-screen overflow-hidden bg-[#102521] text-white lg:flex lg:flex-col lg:justify-between lg:px-12 lg:py-10 xl:px-16">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 opacity-70" style={{ backgroundImage: 'radial-gradient(circle at 78% 14%, rgba(52,211,153,.22), transparent 28%), radial-gradient(circle at 12% 88%, rgba(20,184,166,.14), transparent 30%)' }} />
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 opacity-[0.12]" style={{ backgroundImage: 'radial-gradient(rgba(255,255,255,.75) .8px, transparent .8px)', backgroundSize: '22px 22px', maskImage: 'linear-gradient(135deg, black, transparent 68%)' }} />
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-300 text-xl font-black text-[#102521] shadow-lg shadow-emerald-950/30">B<span className="text-emerald-800">.</span></div>
          <div>
            <div className="text-lg font-bold tracking-tight">BusinessFlow</div>
            <div className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.2em] text-emerald-100/55">ERP · v2.2</div>
          </div>
        </div>

        <div className="relative z-10 my-10 max-w-[660px]">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-emerald-200/15 bg-emerald-100/[0.07] px-3 py-1.5 text-xs font-medium text-emerald-100/85">
            <Sparkles size={14} className="text-emerald-300" />
            {t('loginEyebrow')}
          </div>
          <h2 className="max-w-[620px] text-4xl font-semibold leading-[1.2] tracking-tight xl:text-[54px]">{t('loginHeroTitle')}</h2>
          <p className="mt-5 max-w-xl text-[15px] leading-7 text-slate-300/75">{t('loginHeroBody')}</p>

          <div className="mt-10">
            <p className="mb-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-emerald-100/45">{t('loginBenefitsTitle')}</p>
            <div className="grid gap-3 xl:grid-cols-3">
              {features.map(({ icon: Icon, title, description }) => (
                <div key={title} className="rounded-2xl border border-white/[0.09] bg-white/[0.045] p-4 backdrop-blur-sm">
                  <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-300/10 text-emerald-200"><Icon size={17} /></div>
                  <h3 className="text-sm font-semibold text-white/90">{title}</h3>
                  <p className="mt-1.5 text-xs leading-5 text-slate-300/60">{description}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="relative z-10 flex items-center justify-between border-t border-white/[0.09] pt-5 text-xs text-white/40">
          <span>{t('loginFooter')}</span>
          <span className="font-medium tracking-wide">BUSINESSFLOW · 2.2</span>
        </div>
      </section>

      <main className="relative flex min-h-screen flex-col justify-center px-5 py-16 sm:px-10 lg:px-12 xl:px-16">
        <button
          type="button"
          onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')}
          className="absolute end-5 top-5 inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-600 shadow-sm transition hover:border-emerald-200 hover:bg-emerald-50 hover:text-emerald-800 sm:end-8 sm:top-8"
          aria-label={t('switchLanguage')}
        >
          {lang === 'ar' ? 'EN' : 'عربي'}
        </button>

        <div className="mx-auto w-full max-w-[420px]">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-700 text-lg font-black text-white">B<span className="text-emerald-200">.</span></div>
            <div>
              <div className="font-bold tracking-tight">BusinessFlow</div>
              <div className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-400">ERP · v2.2</div>
            </div>
          </div>

          <div className="mb-8">
            <div className="mb-3 inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-emerald-700">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              {t('signIn')}
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-950 sm:text-[38px]">{t('welcomeBack')}</h1>
            <p className="mt-2 text-sm leading-6 text-slate-500">{t('loginIntro')}</p>
          </div>

          <ErrorBox error={error} />

          <form onSubmit={submit} className="space-y-5">
            <Input
              label={t('email')}
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder={lang === 'ar' ? 'name@company.com' : 'name@company.com'}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              required
            />

            <div>
              <label htmlFor="login-password" className="mb-1.5 block text-sm font-medium text-slate-700">{t('password')}</label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                  required
                  className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 pe-12 text-sm text-slate-900 shadow-sm shadow-slate-900/[0.02] outline-none transition placeholder:text-slate-400 hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((shown) => !shown)}
                  aria-label={showPassword ? t('hidePassword') : t('showPassword')}
                  className="absolute inset-y-0 end-2 flex w-9 items-center justify-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300"
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </div>

            <div className="flex items-center gap-2 text-xs text-slate-400">
              <LockKeyhole size={14} className="text-emerald-700" />
              <span>{t('secureSession')}</span>
            </div>

            <Button type="submit" disabled={busy} className="mt-1 min-h-12 w-full justify-between rounded-xl px-4 text-sm">
              <span>{busy ? t('loading') : t('login')}</span>
              <ArrowRight size={17} className="transition-transform rtl:rotate-180" />
            </Button>
          </form>

          <p className="mt-8 border-t border-slate-100 pt-5 text-xs leading-5 text-slate-400 lg:hidden">{t('loginFooter')}</p>
        </div>
      </main>
    </div>
  )
}
