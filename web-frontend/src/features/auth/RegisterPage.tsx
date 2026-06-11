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
      setError(err instanceof Error ? err.message : '注册失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card className="w-full max-w-[400px] border-white/10 bg-slate-950/70 p-8">
      <div className="mb-8 text-center">
        <div className="mx-auto mb-4 inline-flex rounded-lg border border-[var(--qs-accent)]/20 bg-[var(--qs-accent)]/10 p-3 text-[var(--qs-accent)]">
          <Activity className="h-7 w-7" />
        </div>
        <h1 className="text-3xl font-semibold text-slate-100">QuantSaaS</h1>
        <p className="mt-2 text-sm text-slate-400">{t('common.tagline')}</p>
      </div>
      <form className="space-y-4" onSubmit={onSubmit}>
        <Field label="邮箱" type="email" value={email} onChange={setEmail} disabled={loading} />
        <Field label="密码" type="password" value={password} onChange={setPassword} disabled={loading} />
        <Field label="确认密码" type="password" value={confirmPassword} onChange={setConfirmPassword} disabled={loading} />
        <button
          className="qs-primary inline-flex w-full items-center justify-center gap-2 px-4 py-3 text-sm disabled:cursor-not-allowed disabled:opacity-70"
          disabled={loading}
          type="submit"
        >
          {loading ? <LoaderCircle className="h-4 w-4 animate-spin" /> : null}
          创建账号
        </button>
        {error ? <p className="text-sm text-rose-300">{error}</p> : null}
      </form>
      <p className="mt-6 text-center text-sm text-slate-400">
        已有账号？
        <Link className="ml-2 text-[var(--qs-accent)]" to="/login">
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
      <span className="text-xs font-medium text-slate-500">{label}</span>
      <input
        className="h-11 w-full rounded-md border border-white/10 bg-slate-950/80 px-3 text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-[var(--qs-accent)]/50"
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        type={type}
        value={value}
      />
    </label>
  )
}
