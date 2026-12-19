export type Severity = 'Critical' | 'High' | 'Medium' | 'Low'

export interface TriageResult {
  id: string
  text: string
  severity: Severity
  confidence: number
  probabilities: Record<Severity, number>
  reason: string
  trigger_terms: string[]
  model_terms: string[]
  rule_fired: boolean
  rule_name: string | null
  needs_review: boolean
  route_to: string
  sla: string
  actions: TriageAction[]
  model_version: string
}

export interface TriageAction {
  id: string
  action_type: string
  target: string | null
  description: string
  status: 'executed' | 'pending_approval' | 'rejected' | 'compensated'
  requires_approval: boolean
}

export interface QueueItem {
  id: string
  raw_text: string
  severity: Severity
  confidence: number
  status: string
  route_to: string
  created_at: string
  estimated_wait_min: number
  needs_review: number
  override_count: number
}

export interface MetricsData {
  total_complaints: number
  counts_by_severity: Record<string, number>
  auto_closed_count: number
  share_handled_automatically_pct: number
  overridden_count: number
  override_rate_pct: number
}

export interface SimulationData {
  iterations: number
  sample_size: number
  arrival_order: {
    avg_critical_wait_mean: number
    p95_critical_wait_mean: number
    sla_breaches_mean: number
    human_opened_mean: number
  }
  sift_priority: {
    avg_critical_wait_mean: number
    p95_critical_wait_mean: number
    sla_breaches_mean: number
    human_opened_mean: number
    auto_handled_share_pct: number
  }
  impact: {
    critical_wait_reduction_pct: number
    workload_reduction_pct: number
  }
}

export const SEVERITY_COLOR: Record<Severity, string> = {
  Critical: '#EF4444',
  High: '#F97316',
  Medium: '#F59E0B',
  Low: '#10B981',
}

export const SEVERITY_BG: Record<Severity, string> = {
  Critical: 'bg-red-500/10 text-red-400 border-red-500/30',
  High: 'bg-orange-500/10 text-orange-400 border-orange-500/30',
  Medium: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
  Low: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
}

export const SEVERITY_GLOW: Record<Severity, string> = {
  Critical: 'glow-critical',
  High: 'glow-high',
  Medium: 'glow-medium',
  Low: 'glow-low',
}
