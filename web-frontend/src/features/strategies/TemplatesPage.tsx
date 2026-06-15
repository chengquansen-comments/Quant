import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Sparkles, Trash2 } from 'lucide-react'

import { Card } from '../../shared/ui/Card'
import { CardSkeleton } from '../../shared/ui/skeletons/CardSkeleton'
import { deleteStrategy, getStrategies } from '../../shared/services/strategies'
import { getTemplateCatalog } from './strategyCatalog'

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
      <Card className="overflow-hidden p-0">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1060px] text-left text-sm">
            <thead className="border-b border-white/8 bg-white/[0.02] text-xs uppercase tracking-[0.16em] text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">策略模板</th>
                <th className="px-4 py-3 font-medium">市场</th>
                <th className="px-4 py-3 font-medium">交易对</th>
                <th className="px-4 py-3 font-medium">数据</th>
                <th className="px-4 py-3 font-medium">版本</th>
                <th className="px-4 py-3 font-medium">实例</th>
                <th className="px-4 py-3 font-medium">能力</th>
                <th className="px-4 py-3 text-right font-medium">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {(query.data ?? []).map((template) => {
                const catalog = getTemplateCatalog(template)
                const title = catalog?.title ?? template.name
                const description = template.manifest?.description ?? catalog?.description ?? '面向数字资产管理的可审计策略模板。'
                const pairLabel = (catalog?.pairs ?? ['BTCUSDT']).join(', ')
                const dataIntervals = catalog?.dataIntervals ?? []
                return (
                  <tr key={template.id} className="align-middle text-slate-300 hover:bg-white/[0.025]">
                    <td className="px-4 py-3">
                      <div className="flex min-w-0 items-start gap-3">
                        <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: catalog?.color ?? '#2dd4bf' }} />
                        <div className="min-w-0">
                          <div className="font-medium text-slate-100">{title}</div>
                          <div className="mt-1 max-w-[520px] truncate font-mono text-xs text-slate-500">{template.strategy_id}</div>
                          <div className="mt-1 max-w-[520px] truncate text-xs text-slate-500">{description}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-400">{catalog?.exchange ?? 'Spot'}</td>
                    <td className="px-4 py-3 whitespace-nowrap font-mono text-slate-300">{pairLabel}</td>
                    <td className="px-4 py-3 whitespace-nowrap">{formatDataIntervals(dataIntervals)}</td>
                    <td className="px-4 py-3 whitespace-nowrap font-mono text-slate-400">v{template.version}</td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-400">{formatInstanceCount(template.instance_count, template.trashed_instance_count)}</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      {catalog?.supportsEvolution ? (
                        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-2.5 py-1 text-xs text-[#2dd4bf]">
                          <Sparkles className="h-3.5 w-3.5" />
                          参数优化
                        </span>
                      ) : (
                        <span className="text-xs text-slate-600">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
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
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function formatInstanceCount(active?: number, trashed?: number) {
  const activeCount = active ?? 0
  const trashedCount = trashed ?? 0
  if (!trashedCount) {
    return String(activeCount)
  }
  return `${activeCount} / 回收站 ${trashedCount}`
}

function formatDataIntervals(intervals: string[]) {
  if (!intervals.length) {
    return <span className="text-xs text-slate-600">—</span>
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {intervals.map((interval) => (
        <span key={interval} className="inline-flex h-6 items-center rounded border border-white/8 px-2 font-mono text-xs text-slate-300">
          {interval}
        </span>
      ))}
    </div>
  )
}
