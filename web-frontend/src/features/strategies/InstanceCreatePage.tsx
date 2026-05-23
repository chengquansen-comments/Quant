import { useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight } from 'lucide-react'

import { Card } from '../../shared/ui/Card'
import { getStrategies } from '../../shared/services/strategies'
import { createInstance } from '../../shared/services/instances'
import { getCatalogItem } from './strategyCatalog'

export function InstanceCreatePage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [step, setStep] = useState<1 | 2>(1)
  const [selectedTemplateID, setSelectedTemplateID] = useState<number>(Number(searchParams.get('template')) || 0)
  const [name, setName] = useState('')
  const [capitalQuota, setCapitalQuota] = useState(1000)
  const [monthlyInject, setMonthlyInject] = useState(200)
  const [coldSealedBTC, setColdSealedBTC] = useState(0)
  const [riskPreference, setRiskPreference] = useState(35)

  const templatesQuery = useQuery({
    queryKey: ['strategies'],
    queryFn: getStrategies,
  })

  const createMutation = useMutation({
    mutationFn: createInstance,
    onSuccess: (instance) => {
      navigate(`/?instance=${instance.id}`, {
        state: { notice: '实例已创建' },
        replace: true,
      })
    },
  })

  const selectedTemplate = useMemo(
    () => templatesQuery.data?.find((template) => template.id === selectedTemplateID) ?? null,
    [selectedTemplateID, templatesQuery.data],
  )

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <Card className="p-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-slate-100">创建实例</h1>
            <p className="mt-2 text-sm text-slate-500">选择策略模板并配置资金参数，创建新的运行实例。</p>
          </div>
          <div className="rounded-full border border-white/8 px-4 py-2 text-sm text-slate-400">Step {step} / 2</div>
        </div>
      </Card>

      {step === 1 ? (
        <Card className="p-6">
          <h2 className="text-lg font-semibold text-slate-100">选择策略模板</h2>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {(templatesQuery.data ?? []).map((template) => {
              const catalog = getCatalogItem(template.strategy_id)
              const active = selectedTemplateID === template.id
              return (
                <button
                  key={template.id}
                  className={`rounded-3xl border p-5 text-left transition ${active ? 'border-[#2dd4bf]/20 bg-[#2dd4bf]/[0.06]' : 'border-white/6 bg-white/[0.02]'}`}
                  onClick={() => setSelectedTemplateID(template.id)}
                  type="button"
                >
                  <div className="text-lg font-semibold text-slate-100">{catalog?.title ?? template.name}</div>
                  <div className="mt-2 text-sm leading-6 text-slate-400">{catalog?.description}</div>
                </button>
              )
            })}
          </div>
          <div className="mt-6 flex justify-end">
            <button
              className="inline-flex items-center gap-2 rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
              disabled={!selectedTemplateID}
              onClick={() => setStep(2)}
              type="button"
            >
              下一步
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </Card>
      ) : (
        <Card className="p-6">
          <div className="mb-6 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-100">填写实例配置</h2>
              <p className="mt-2 text-sm text-slate-500">{getCatalogItem(selectedTemplate?.strategy_id ?? '')?.title ?? selectedTemplate?.name}</p>
              {selectedTemplate && !selectedTemplate.is_spot ? (
                <p className="mt-2 text-sm text-amber-300">该模板当前仅支持研究与回测，暂不创建实盘实例。</p>
              ) : null}
            </div>
            <button
              className="inline-flex items-center gap-2 rounded-full border border-white/8 px-4 py-2 text-sm text-slate-300 hover:text-[#2dd4bf]"
              onClick={() => setStep(1)}
              type="button"
            >
              <ArrowLeft className="h-4 w-4" />
              返回
            </button>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <Field label="实例名称" value={name} onChange={setName} />
            <Field label="交易对" value="BTCUSDT" onChange={() => undefined} disabled />
            <Field label="初始资金配额 (USDT)" type="number" value={String(capitalQuota)} onChange={(value) => setCapitalQuota(Number(value))} />
            <Field label="月度注资金额 (USDT)" type="number" value={String(monthlyInject)} onChange={(value) => setMonthlyInject(Number(value))} />
            <Field label="封存资产量 (BTC)" type="number" value={String(coldSealedBTC)} onChange={(value) => setColdSealedBTC(Number(value))} />
            <div className="rounded-3xl border border-white/6 bg-white/[0.02] p-4">
              <div className="text-xs uppercase tracking-[0.22em] text-slate-500">风险偏好</div>
              <input
                className="mt-4 w-full accent-[#2dd4bf]"
                max={80}
                min={10}
                onChange={(event) => setRiskPreference(Number(event.target.value))}
                type="range"
                value={riskPreference}
              />
              <div className="mt-2 text-sm text-slate-400">最大可接受回撤：{riskPreference}%</div>
            </div>
          </div>

          <div className="mt-6 flex justify-end">
            <button
              className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
              disabled={createMutation.isPending || !selectedTemplateID || !selectedTemplate?.is_spot}
              onClick={() =>
                createMutation.mutate({
                  template_id: selectedTemplateID,
                  name: name || (getCatalogItem(selectedTemplate?.strategy_id ?? '')?.title ?? 'BTC Instance'),
                  symbol: 'BTCUSDT',
                  capital_quota_usdt: capitalQuota,
                  monthly_inject_usdt: monthlyInject,
                  cold_sealed_btc: coldSealedBTC,
                })
              }
              type="button"
            >
              创建实例
            </button>
          </div>
        </Card>
      )}
    </div>
  )
}

function Field({
  label,
  value,
  onChange,
  type = 'text',
  disabled = false,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  type?: string
  disabled?: boolean
}) {
  return (
    <label className="rounded-3xl border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <input
        className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        type={type}
        value={value}
      />
    </label>
  )
}
