import { useQuery } from '@tanstack/react-query'

import { Card } from '../../shared/ui/Card'
import { getSystemStatus } from '../../shared/services/system'
import { formatAsset, formatDateTime } from '../../shared/lib/format'

export function AgentsPage() {
  const query = useQuery({
    queryKey: ['system-status', 'agents-page'],
    queryFn: getSystemStatus,
    refetchInterval: 30000,
  })
  const accountBalances = query.data?.account_balances ?? []

  return (
    <div className="space-y-4">
      <Card className="p-6">
        <div className="flex items-center gap-4">
          <span className={`h-4 w-4 rounded-full ${query.data?.api_connected ? 'animate-pulse bg-[#2dd4bf]' : 'bg-slate-500'}`} />
          <div>
            <h1 className="text-2xl font-semibold text-slate-100">{query.data?.api_connected ? '执行端已连接' : '执行端未连接，交易将暂停'}</h1>
            <p className="mt-2 text-sm text-slate-500">API 配置状态：{query.data?.api_configured ? '已配置' : '未配置'}</p>
            <p className="mt-1 text-sm text-slate-500">最后余额同步：{formatDateTime(query.data?.last_balance_synced_at_ms)}</p>
          </div>
        </div>
      </Card>

      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">账户持仓</h2>
            <div className="mt-1 text-sm text-slate-500">已同步资产：{accountBalances.length}</div>
          </div>
          <div className="rounded-lg border border-white/8 px-3 py-2 text-xs text-slate-400">
            {query.data?.api_configured ? '已配置' : '未配置'}
          </div>
        </div>
        <div className="mt-5 overflow-x-auto">
          {accountBalances.length > 0 ? (
            <table className="w-full min-w-[680px] text-left text-sm">
              <thead className="border-b border-white/8 text-xs uppercase tracking-[0.18em] text-slate-500">
                <tr>
                  <th className="py-3 pr-4 font-medium">资产</th>
                  <th className="py-3 pr-4 font-medium">可用</th>
                  <th className="py-3 pr-4 font-medium">冻结</th>
                  <th className="py-3 pr-4 font-medium">合计</th>
                  <th className="py-3 font-medium">同步时间</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/6">
                {accountBalances.map((balance) => (
                  <tr key={balance.asset} className="text-slate-300">
                    <td className="py-4 pr-4 font-semibold text-slate-100">{balance.asset}</td>
                    <td className="py-4 pr-4 font-mono">{formatAsset(balance.available)}</td>
                    <td className="py-4 pr-4 font-mono">{formatAsset(balance.frozen)}</td>
                    <td className="py-4 pr-4 font-mono text-slate-100">{formatAsset(balance.total)}</td>
                    <td className="py-4 text-slate-500">{formatDateTime(balance.last_synced_at_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="rounded-lg border border-white/6 bg-white/[0.02] px-4 py-5 text-sm text-slate-500">暂无同步持仓</div>
          )}
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Agent 配置说明</h2>
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <StepCard index={1} title="下载 LocalAgent 二进制" body="当前页面预留下载位，后续可绑定发布产物链接。" />
          <StepCard index={2} title="创建 config.agent.yaml" body="将交易所 API Key、Secret、Passphrase 仅写入本地配置文件，不上传到云端。" />
          <StepCard index={3} title="启动 Agent" body="运行本地执行端，确认它与 SaaS 建立 WebSocket 连接并完成余额同步。" />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">API 配置检查</h2>
        <div className="mt-4 text-sm text-slate-400">SaaS 只显示配置状态，不展示任何敏感字段。最后状态检查时间：{formatDateTime(Date.now())}</div>
      </Card>
    </div>
  )
}

function StepCard({ index, title, body }: { index: number; title: string; body: string }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-5">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">Step {index}</div>
      <div className="mt-3 text-lg font-semibold text-slate-100">{title}</div>
      <p className="mt-3 text-sm leading-6 text-slate-400">{body}</p>
    </div>
  )
}
