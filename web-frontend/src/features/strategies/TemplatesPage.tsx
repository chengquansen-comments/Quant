import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Sparkles, Trash2 } from 'lucide-react'

import { Card } from '../../shared/ui/Card'
import { CardSkeleton } from '../../shared/ui/skeletons/CardSkeleton'
import { deleteStrategy, getStrategies } from '../../shared/services/strategies'
import { getCatalogItem } from './strategyCatalog'

export function TemplatesPage() {
  const queryClient = useQueryClient()
  const [confirmID, setConfirmID] = useState<number | null>(null)
  const query = useQuery({
    queryKey: ['strategies'],
    queryFn: getStrategies,
  })
  const deleteMutation = useMutation({
    mutationFn: deleteStrategy,
    onSuccess: async () => {
      setConfirmID(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['strategies'] }),
        queryClient.invalidateQueries({ queryKey: ['trash'] }),
      ])
    },
  })

  if (query.isLoading) {
    return (
      <div className="grid gap-4 lg:grid-cols-2">
        <CardSkeleton />
        <CardSkeleton />
      </div>
    )
  }

  const deleteError = deleteMutation.error instanceof Error ? deleteMutation.error.message : null

  return (
    <div className="space-y-4">
      {deleteError ? (
        <div className="rounded-lg border border-rose-500/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">{deleteError}</div>
      ) : null}
      <div className="grid gap-4 lg:grid-cols-2">
        {(query.data ?? []).map((template) => {
          const catalog = getCatalogItem(template.strategy_id)
          return (
            <Card key={template.id} className="overflow-hidden p-0">
              <div className="h-1" style={{ backgroundColor: catalog?.color ?? '#2dd4bf' }} />
              <div className="p-6">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <h1 className="text-2xl font-semibold text-slate-100">{catalog?.title ?? template.name}</h1>
                    <p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">
                      {template.manifest?.description ?? catalog?.description ?? '面向数字资产管理的可审计策略模板。'}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
                    {catalog?.supportsEvolution ? (
                      <div className="inline-flex items-center gap-2 rounded-full border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-3 py-1 text-xs text-[#2dd4bf]">
                        <Sparkles className="h-3.5 w-3.5" />
                        支持参数优化
                      </div>
                    ) : null}
                    {confirmID === template.id ? (
                      <button
                        className="rounded-full border border-rose-500/20 px-3 py-1 text-xs text-rose-300 disabled:opacity-60"
                        disabled={deleteMutation.isPending}
                        onClick={() => deleteMutation.mutate(template.id)}
                        type="button"
                      >
                        确认删除
                      </button>
                    ) : (
                      <button
                        className="rounded-full border border-white/8 p-2 text-slate-400 hover:text-rose-300"
                        onClick={() => setConfirmID(template.id)}
                        title="移入回收站"
                        type="button"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
                <div className="mt-6 grid gap-4 md:grid-cols-3">
                  <Meta label="交易所" value={catalog?.exchange ?? 'Spot'} />
                  <Meta label="交易对" value={(catalog?.pairs ?? ['BTCUSDT']).join(', ')} />
                  <Meta label="版本" value={template.version} />
                </div>
              </div>
            </Card>
          )
        })}
      </div>
    </div>
  )
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className="mt-2 text-sm font-medium text-slate-200">{value}</div>
    </div>
  )
}
