import { useState } from 'react'
import { motion } from 'framer-motion'
import { CheckCircle2, Clock3, RotateCcw, ShieldCheck, Undo2 } from 'lucide-react'
import AIToolApproval, { type ToolCall } from '@/components/kokonutui/ai-tool-approval'
import { SEVERITY_BG, type Severity, type TriageResult } from '../types'

interface Props {
  result: TriageResult
  onUpdate: () => void
}

export function ResultCard({ result, onUpdate }: Props) {
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')

  async function postJson(path: string, body?: object) {
    setBusy(true)
    setNotice('')
    try {
      const response = await fetch(path, {
        method: 'POST',
        headers: body ? { 'Content-Type': 'application/json' } : undefined,
        body: body ? JSON.stringify(body) : undefined,
      })
      if (!response.ok) throw new Error(await response.text())
      setNotice('Updated')
      onUpdate()
    } catch {
      setNotice('Action failed')
    } finally {
      setBusy(false)
    }
  }

  async function override(severity: Severity) {
    await postJson(`/complaints/${result.id}/override`, {
      new_severity: severity,
      agent_name: 'support_agent',
    })
  }

  const approvalCalls: ToolCall[] = result.actions
    .filter((action) => action.requires_approval && action.status === 'pending_approval')
    .map((action) => ({
      destructive: true,
      id: action.id,
      input: { complaint: result.id, action: action.description },
      reason: 'This is a simulated risky account action. Approval is recorded in the audit log.',
      state: 'approval-requested',
      title: 'Approve simulated account action',
      tool: 'account_action',
    }))

  return (
    <motion.section
      layout
      className={`app-panel-dark p-5 ${SEVERITY_BG[result.severity]}`}
    >
      <div className="grid gap-5 lg:grid-cols-[1fr_240px]">
        <div>
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="font-mono text-xs text-zinc-500">{result.id}</p>
              <h2 className="mt-1 text-2xl font-bold text-white">{result.severity}</h2>
            </div>
            <div className="rounded-full border border-zinc-700 px-3 py-1 font-mono text-xs text-zinc-300">
              {Math.round(result.confidence * 100)}% confidence
            </div>
          </div>

          <blockquote className="mt-4 border-l-2 border-zinc-700 pl-4 text-sm leading-6 text-zinc-300">
            {result.text}
          </blockquote>

          <div className="mt-4 rounded-xl border border-zinc-800 bg-zinc-900/70 p-3 text-sm text-zinc-300">
            {result.reason}
          </div>

          <div className="mt-4">
            <p className="mb-2 text-xs font-medium uppercase tracking-wider text-zinc-500">Probability</p>
            {(Object.entries(result.probabilities) as [Severity, number][]).map(([severity, value]) => (
              <div key={severity} className="mb-2 grid grid-cols-[64px_1fr_42px] items-center gap-2 text-xs">
                <span className="text-zinc-400">{severity}</span>
                <div className="h-1.5 overflow-hidden rounded-full bg-zinc-800">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${value * 100}%` }}
                    className={`h-full ${SEVERITY_BG[severity].split(' ')[0]}`}
                  />
                </div>
                <span className="text-right font-mono text-zinc-500">{Math.round(value * 100)}%</span>
              </div>
            ))}
          </div>
        </div>

        <aside className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-zinc-200">
            <Clock3 className="h-4 w-4" /> {result.sla} SLA
          </div>
          <p className="mt-1 text-xs text-zinc-500">Route: {result.route_to}</p>
          {result.needs_review && (
            <p className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-2 text-xs text-amber-300">
              Human review required
            </p>
          )}

          <div className="mt-4 space-y-2">
            {result.actions.length === 0 ? (
              <p className="text-xs text-zinc-500">No automated actions</p>
            ) : result.actions.filter((action) => action.status !== 'pending_approval').map(action => (
              <div key={action.id} className="flex items-start gap-2 rounded-lg border border-zinc-800 p-2">
                {action.status === 'executed' ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 text-emerald-400" />
                ) : action.status === 'pending_approval' ? (
                  <ShieldCheck className="mt-0.5 h-3.5 w-3.5 text-amber-400" />
                ) : (
                  <RotateCcw className="mt-0.5 h-3.5 w-3.5 text-zinc-500" />
                )}
                <div className="min-w-0 flex-1">
                  <p className="text-xs text-zinc-300">{action.description}</p>
                </div>
              </div>
            ))}
          </div>
          {approvalCalls.length > 0 && (
            <div className="mt-4 border-t border-white/10 pt-4">
              <p className="mb-2 text-xs font-medium uppercase tracking-wider text-red-200">Approval required</p>
              <AIToolApproval
                calls={approvalCalls}
                className="max-w-none"
                onRespond={(actionId, approved) => {
                  if (approved) {
                    void postJson(`/actions/${actionId}/approve`, { agent_name: 'support_agent' })
                  } else {
                    setNotice('The action is still pending approval.')
                  }
                }}
              />
            </div>
          )}
        </aside>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-zinc-800 pt-4">
        {(['Critical', 'High', 'Medium', 'Low'] as Severity[]).map(severity => (
          <button
            key={severity}
            disabled={busy}
            onClick={() => override(severity)}
            className="rounded-lg border border-zinc-700 px-3 py-1.5 text-xs text-zinc-300 hover:border-zinc-500"
          >
            Set {severity}
          </button>
        ))}
        <button
          disabled={busy}
          onClick={() => postJson(`/complaints/${result.id}/undo`)}
          className="ml-auto flex items-center gap-1.5 rounded-lg border border-zinc-700 px-3 py-1.5 text-xs text-zinc-300"
        >
          <Undo2 className="h-3.5 w-3.5" /> Undo
        </button>
        {notice && <span className="w-full text-right text-xs text-zinc-500" role="status">{notice}</span>}
      </div>
    </motion.section>
  )
}
