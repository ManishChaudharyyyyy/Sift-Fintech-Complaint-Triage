import type { Severity, TriageResult } from './types'

/** Offline keyword-based fallback when API is down (Demo Mode). */
export function keywordFallback(text: string): TriageResult {
  const lower = text.toLowerCase()
  let severity: Severity = 'Low'

  const criticalKeywords = ['fraud', 'hack', 'scam', 'unauthorized', 'fir', 'rbi', 'ombudsman', 'police', 'court', 'lawyer', 'dhokha', 'chori', 'phishing', 'otp chori']
  const highKeywords = ['frozen', 'blocked', 'emi', 'failed transaction', 'account blocked', 'money deducted', 'nahi aaya', 'nahi mila']
  const mediumKeywords = ['charged', 'incorrect', 'fee', 'dispute', 'wrong', 'extra charge', 'refund']

  if (criticalKeywords.some(k => lower.includes(k))) severity = 'Critical'
  else if (highKeywords.some(k => lower.includes(k))) severity = 'High'
  else if (mediumKeywords.some(k => lower.includes(k))) severity = 'Medium'

  const probMap: Record<Severity, number> = { Critical: 0.1, High: 0.1, Medium: 0.1, Low: 0.1 }
  probMap[severity] = 0.7

  return {
    id: `DEMO-${Math.random().toString(36).slice(2, 10).toUpperCase()}`,
    text,
    severity,
    confidence: 0.70,
    probabilities: probMap,
    reason: `Demo mode (API offline): "${severity}" detected via keyword rules.`,
    trigger_terms: criticalKeywords.filter(k => lower.includes(k)).slice(0, 3),
    model_terms: [],
    rule_fired: true,
    rule_name: 'keyword_fallback',
    needs_review: true,
    route_to: severity === 'Critical' ? 'escalation_team' : 'support_team',
    sla: severity === 'Critical' ? '4 hours' : '24 hours',
    actions: [],
    model_version: 'demo-keyword-v1',
  }
}

export function clamp(val: number, min: number, max: number) {
  return Math.min(Math.max(val, min), max)
}

export function formatWait(minutes: number): string {
  if (minutes < 1) return '< 1 min'
  if (minutes < 60) return `${Math.round(minutes)} min`
  return `${(minutes / 60).toFixed(1)} h`
}
