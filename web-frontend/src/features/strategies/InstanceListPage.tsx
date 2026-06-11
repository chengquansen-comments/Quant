import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Trash2 } from 'lucide-react'

import { Card } from '../../shared/ui/Card'
import { TableSkeleton } from '../../shared/ui/skeletons/TableSkeleton'
import { formatMoney, formatRelative } from '../../shared/lib/format'
import { getDashboard } from '../../shared/services/dashboard'
import { bindInstanceActiveGene, deleteInstance } from '../../shared/services/instances'
import { StatusBadge } from '../../shared/ui/StatusBadge'
import { getCatalogItem } from './strategyCatalog'

export function InstanceListPage() {
  const queryClient = useQueryClient()
  const [confirmID, setConfirmID] = useState<number | null>(null)
  const dashboardQuery = useQuery({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    refetchInterval: 60000,
  })

  const deleteMutation = useMutation({
    mutationFn: deleteInstance,
    onSuccess: async () => {
      setConfirmID(null)
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
  const bindMutation = useMutation({
    mutationFn: (id: number) => bindInstanceActiveGene(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  if (dashboardQuery.isLoading) {
    return <TableSkeleton />
  }

  const portfolios = dashboardQuery.data?.portfolios ?? []
  const instances = dashboardQuery.data?.instances ?? []

  return (
    <Card className="p-6">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">实例管理</h1>
          <p className="mt-2 text-sm text-slate-500">集中查看所有策略实例的状态、规模与跳转入口</p>
        </div>
        <Link className="inline-flex items-center gap-2 rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950" to="/instances/new">
          创建新实例
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
      <div className="space-y-3">
        {instances.map((instance) => {
          const portfolio = portfolios.find((row) => row.instance_id === instance.id)
          const catalog = getCatalogItem(instance.template?.strategy_id ?? 'sigbalance-btc-spot')
          return (
            <div key={instance.id} className="grid gap-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 lg:grid-cols-[2fr_1fr_1fr_1fr_auto] lg:items-center">
              <div>
                <div className="text-base font-semibold text-slate-100">{instance.name}</div>
                <div className="mt-1 text-sm text-slate-500">
                  {catalog?.title ?? instance.template?.name} · {instance.symbol} · 参数 {instance.active_gene_id ? `#${instance.active_gene_id}` : '全局'}
                </div>
              </div>
              <StatusBadge status={instance.status.toLowerCase()} />
              <div className="font-mono text-slate-100">{formatMoney(portfolio?.total_equity ?? 0)} USDT</div>
              <div className="text-sm text-slate-400">{formatRelative(instance.created_at)}</div>
              <div className="flex items-center gap-2">
                <Link className="rounded-full border border-white/8 px-3 py-2 text-sm text-slate-300 hover:text-[#2dd4bf]" to={`/?instance=${instance.id}`}>
                  Dashboard
                </Link>
                <Link className="rounded-full border border-white/8 px-3 py-2 text-sm text-slate-300 hover:text-[#2dd4bf]" to={`/backtesting?instance=${instance.id}`}>
                  回测
                </Link>
                <button
                  className="rounded-full border border-white/8 px-3 py-2 text-sm text-slate-300 hover:text-[#2dd4bf] disabled:opacity-60"
                  disabled={bindMutation.isPending}
                  onClick={() => bindMutation.mutate(instance.id)}
                  type="button"
                >
                  同步参数
                </button>
                {confirmID === instance.id ? (
                  <button
                    className="rounded-full border border-rose-500/20 px-3 py-2 text-sm text-rose-300"
                    onClick={() => deleteMutation.mutate(instance.id)}
                    type="button"
                  >
                    确认删除
                  </button>
                ) : (
                  <button
                    className="rounded-full border border-white/8 p-2 text-slate-400 hover:text-rose-300"
                    onClick={() => setConfirmID(instance.id)}
                    type="button"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </Card>
  )
}
