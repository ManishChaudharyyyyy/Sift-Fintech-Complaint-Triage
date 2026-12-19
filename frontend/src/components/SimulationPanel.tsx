import { BarChart3, RefreshCw } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import MetricCard from '@/components/kokonutui/metric-card'
import type { SimulationData } from '../types'

interface Props {
  data: SimulationData | null
  onRefresh: () => void
}

export function SimulationPanel({ data, onRefresh }: Props) {
  if (!data) {
    return <div className="rounded-2xl border border-zinc-800 p-8 text-center text-sm text-zinc-500">Loading simulation…</div>
  }

  const chartData = [
    { name: 'Arrival', wait: data.arrival_order.avg_critical_wait_mean },
    { name: 'Sift', wait: data.sift_priority.avg_critical_wait_mean },
  ]
  const comparisonSnapshot = [
    { date: '2026-11-28', parts: [data.arrival_order.avg_critical_wait_mean, data.sift_priority.avg_critical_wait_mean] },
    { date: '2026-11-29', parts: [data.arrival_order.avg_critical_wait_mean, data.sift_priority.avg_critical_wait_mean] },
  ]

  return (
    <section className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-5">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <h2 className="flex items-center gap-2 font-semibold text-zinc-200">
            <BarChart3 className="h-4 w-4" /> Queue Simulation
          </h2>
          <p className="text-xs text-zinc-500">{data.iterations} runs · {data.sample_size} complaints</p>
        </div>
        <button onClick={onRefresh} className="rounded-lg border border-zinc-700 p-2 text-zinc-400" aria-label="Refresh simulation">
          <RefreshCw className="h-4 w-4" />
        </button>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <div className="h-64 rounded-xl border border-zinc-800 p-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid stroke="#27272a" vertical={false} />
              <XAxis dataKey="name" stroke="#71717a" fontSize={12} />
              <YAxis stroke="#71717a" fontSize={12} />
              <Tooltip contentStyle={{ background: '#18181b', border: '1px solid #3f3f46', borderRadius: 8 }} />
              <Bar dataKey="wait" fill="#ef4444" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-1">
          <Metric label="Wait reduction" value={`${data.impact.critical_wait_reduction_pct}%`} />
          <Metric label="Workload reduction" value={`${data.impact.workload_reduction_pct}%`} />
          <Metric label="Critical p95" value={`${data.sift_priority.p95_critical_wait_mean} min`} />
          <Metric label="SLA breaches" value={data.sift_priority.sla_breaches_mean.toString()} />
        </div>
      </div>

      <div className="mt-4 rounded-xl border border-zinc-800 bg-zinc-950/30 p-3">
        <MetricCard
          className="max-w-none dark"
          data={comparisonSnapshot}
          defaultPeriod={1}
          events={[]}
          format="number"
          label="Critical wait comparison (minutes)"
          periods={[1]}
          segments={["Arrival order", "Sift priority"]}
        />
        <p className="mt-3 text-xs text-zinc-500">Interactive snapshot of the current simulation aggregates; it is not a historical trend.</p>
      </div>
    </section>
  )
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-950/40 p-3">
      <p className="text-xs text-zinc-500">{label}</p>
      <p className="mt-1 font-mono text-xl text-white">{value}</p>
    </div>
  )
}
