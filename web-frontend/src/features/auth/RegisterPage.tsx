import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, LoaderCircle } from 'lucide-react'

import { useAuth } from '../../app/AuthProvider'
import { useI18n } from '../../i18n/I18nProvider'
import { registerRequest } from '../../shared/services/auth'
import { Card } from '../../shared/ui/Card'

export function RegisterPage() {
  const navigate = useNavigate()
  const { login } = useAuth()
  const { t } = useI18n()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmPassword) {
      setError('两次输入的密码不一致')
      return
    }

    setLoading(true)
    setError('')
    try {
      const response = await registerRequest(email, password)
      login(response.token, response.user)
      navigate('/', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Register failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card className="w-full max-w-[400px] border-white/10 bg-slate-900/60 p-8">
      <div className="mb-8 text-center">
        <div className="mx-auto mb-4 inline-flex rounded-2xl border border-[#ff8c6b]/20 bg-[#ff8c6b]/10 p-3 text-[#ff8c6b]">
          <Activity className="h-7 w-7" />
        </div>
        <h1 className="text-3xl font-semibold text-slate-200">QuantSaaS</h1>
        <p className="mt-2 text-sm text-slate-400">{t('common.tagline')}</p>
      </div>
      <form className="space-y-4" onSubmit={onSubmit}>
        <Field label="Email" type="email" value={email} onChange={setEmail} disabled={loading} />
        <Field label="Password" type="password" value={password} onChange={setPassword} disabled={loading} />
        <Field label="Confirm Password" type="password" value={confirmPassword} onChange={setConfirmPassword} disabled={loading} />
        <button
          className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-[#2dd4bf] px-4 py-3 text-sm font-semibold tracking-[0.22em] text-slate-950 uppercase transition hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-70"
          disabled={loading}
          type="submit"
        >
          {loading ? <LoaderCircle className="h-4 w-4 animate-spin" /> : null}
          Create Account
        </button>
        {error ? <p className="text-sm text-rose-400">{error}</p> : null}
      </form>
      <p className="mt-6 text-center text-sm text-slate-400">
        已有账号？
        <Link className="ml-2 text-[#2dd4bf]" to="/login">
          登录
        </Link>
      </p>
    </Card>
  )
}

function Field({
  label,
  type,
  value,
  onChange,
  disabled,
}: {
  label: string
  type: string
  value: string
  onChange: (value: string) => void
  disabled: boolean
}) {
  return (
    <label className="block space-y-2">
      <span className="text-xs tracking-[0.22em] text-slate-500 uppercase">{label}</span>
      <input
        className="w-full rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3 text-slate-100 outline-none transition focus:border-[#2dd4bf]"
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        type={type}
        value={value}
      />
    </label>
  )
}
