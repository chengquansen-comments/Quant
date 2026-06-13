import { useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RotateCcw, Trash2 } from 'lucide-react'

import { formatRelative } from '../../shared/lib/format'
import type { Instance, Template } from '../../shared/services/dashboard'
import { getCatalogItem } from './strategyCatalog'
import {
  getTrash,
  purgeInstance,
  purgeStrategy,
  restoreInstance,
  restoreStrategy,
} from '../../shared/services/trash'
import { Card } from '../../shared/ui/Card'
import { TableSkeleton } from '../../shared/ui/skeletons/TableSkeleton'

type ConfirmTarget = `${'instance' | 'template'}:${number}` | null

export function TrashPage() {
  const queryClient = useQueryClient()
  const [confirmTarget, setConfirmTarget] = useState<ConfirmTarget>(null)
  const trashQuery = useQuery({
    queryKey: ['trash'],
    queryFn: getTrash,
  })

  const invalidate = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['trash'] }),
      queryClient.invalidateQueries({ queryKey: ['strategies'] }),
      queryClient.invalidateQueries({ queryKey: ['dashboard'] }),
    ])
  }

  const restoreInstanceMutation = useMutation({ mutationFn: restoreInstance, onSuccess: invalidate })
  const restoreTemplateMutation = useMutation({ mutationFn: restoreStrategy, onSuccess: invalidate })
  const purgeInstanceMutation = useMutation({
    mutationFn: purgeInstance,
    onSuccess: async () => {
      setConfirmTarget(null)
      await invalidate()
    },
  })
  const purgeTemplateMutation = useMutation({
    mutationFn: purgeStrategy,
    onSuccess: async () => {
      setConfirmTarget(null)
      await invalidate()
    },
  })

  if (trashQuery.isLoading) {
    return <TableSkeleton />
  }

  const instances = trashQuery.data?.instances ?? []
  const templates = trashQuery.data?.templates ?? []
  const mutationError = [
    restoreInstanceMutation.error,
    restoreTemplateMutation.error,
    purgeInstanceMutation.error,
    purgeTemplateMutation.error,
  ].find((error): error is Error => error instanceof Error)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">回收站</h1>
        <p className="mt-2 text-sm text-slate-500">恢复误删的策略模板和实例，或彻底清理不再需要的记录。</p>
      </div>
      {mutationError ? (
        <div className="rounded-lg border border-rose-500/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">{mutationError.message}</div>
      ) : null}
      <TrashSection title="策略实例" empty="暂无已删除实例">
        {instances.map((instance) => (
          <InstanceTrashRow
            confirmTarget={confirmTarget}
            instance={instance}
            key={instance.id}
            onConfirm={setConfirmTarget}
            onPurge={(id) => purgeInstanceMutation.mutate(id)}
            onRestore={(id) => restoreInstanceMutation.mutate(id)}
            pending={restoreInstanceMutation.isPending || purgeInstanceMutation.isPending}
          />
        ))}
      </TrashSection>
      <TrashSection title="策略模板" empty="暂无已删除模板">
        {templates.map((template) => (
          <TemplateTrashRow
            confirmTarget={confirmTarget}
            key={template.id}
            onConfirm={setConfirmTarget}
            onPurge={(id) => purgeTemplateMutation.mutate(id)}
            onRestore={(id) => restoreTemplateMutation.mutate(id)}
            pending={restoreTemplateMutation.isPending || purgeTemplateMutation.isPending}
            template={template}
          />
        ))}
      </TrashSection>
    </div>
  )
}

function TrashSection({
  children,
  empty,
  title,
}: {
  children: ReactNode
  empty: string
  title: string
}) {
  const hasRows = Array.isArray(children) ? children.length > 0 : Boolean(children)
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold text-slate-100">{title}</h2>
      <div className="mt-4 space-y-3">
        {hasRows ? children : <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">{empty}</div>}
      </div>
    </Card>
  )
}

function InstanceTrashRow({
  confirmTarget,
  instance,
  onConfirm,
  onPurge,
  onRestore,
  pending,
}: {
  confirmTarget: ConfirmTarget
  instance: Instance
  onConfirm: (target: ConfirmTarget) => void
  onPurge: (id: number) => void
  onRestore: (id: number) => void
  pending: boolean
}) {
  const catalog = getCatalogItem(instance.template?.strategy_id ?? '')
  return (
    <TrashRow
      confirmKey={`instance:${instance.id}`}
      confirmTarget={confirmTarget}
      deletedAt={instance.deleted_at}
      meta={`${catalog?.title ?? instance.template?.name ?? '策略模板'} · ${instance.symbol}`}
      name={instance.name}
      onConfirm={onConfirm}
      onPurge={() => onPurge(instance.id)}
      onRestore={() => onRestore(instance.id)}
      pending={pending}
    />
  )
}

function TemplateTrashRow({
  confirmTarget,
  onConfirm,
  onPurge,
  onRestore,
  pending,
  template,
}: {
  confirmTarget: ConfirmTarget
  onConfirm: (target: ConfirmTarget) => void
  onPurge: (id: number) => void
  onRestore: (id: number) => void
  pending: boolean
  template: Template
}) {
  const catalog = getCatalogItem(template.strategy_id)
  return (
    <TrashRow
      confirmKey={`template:${template.id}`}
      confirmTarget={confirmTarget}
      deletedAt={template.deleted_at}
      meta={`${template.strategy_id} · ${template.version}`}
      name={catalog?.title ?? template.name}
      onConfirm={onConfirm}
      onPurge={() => onPurge(template.id)}
      onRestore={() => onRestore(template.id)}
      pending={pending}
      warning={
        (template.instance_count ?? 0) > 0
          ? `仍有 ${template.instance_count} 个实例引用该模板，彻底删除后这些实例会失效。`
          : undefined
      }
    />
  )
}

function TrashRow({
  confirmKey,
  confirmTarget,
  deletedAt,
  meta,
  name,
  onConfirm,
  onPurge,
  onRestore,
  pending,
  warning,
}: {
  confirmKey: NonNullable<ConfirmTarget>
  confirmTarget: ConfirmTarget
  deletedAt?: string | null
  meta: string
  name: string
  onConfirm: (target: ConfirmTarget) => void
  onPurge: () => void
  onRestore: () => void
  pending: boolean
  warning?: string
}) {
  const confirming = confirmTarget === confirmKey
  return (
    <div className="grid gap-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 md:grid-cols-[minmax(0,1fr)_180px_auto] md:items-center">
      <div className="min-w-0">
        <div className="truncate text-base font-semibold text-slate-100">{name}</div>
        <div className="mt-1 truncate text-sm text-slate-500">{meta}</div>
      </div>
      <div className="text-sm text-slate-500">{deletedAt ? formatRelative(deletedAt) : '删除时间未知'}</div>
      <div className="flex flex-wrap items-center gap-2 md:justify-end">
        <button
          className="inline-flex items-center gap-2 rounded-full border border-[#2dd4bf]/20 px-3 py-2 text-sm text-[#2dd4bf] disabled:opacity-60"
          disabled={pending}
          onClick={onRestore}
          type="button"
        >
          <RotateCcw className="h-4 w-4" />
          恢复
        </button>
        {confirming ? (
          <div className="flex flex-wrap items-center justify-end gap-2">
            {warning ? <span className="max-w-[260px] text-xs leading-5 text-amber-300">{warning}</span> : null}
            <button
              className="rounded-full border border-rose-500/20 px-3 py-2 text-sm text-rose-300 disabled:opacity-60"
              disabled={pending}
              onClick={onPurge}
              type="button"
            >
              {warning ? '仍要彻底删除' : '彻底删除'}
            </button>
          </div>
        ) : (
          <button
            className="rounded-full border border-white/8 p-2 text-slate-400 hover:text-rose-300"
            disabled={pending}
            onClick={() => onConfirm(confirmKey)}
            title="彻底删除"
            type="button"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  )
}
