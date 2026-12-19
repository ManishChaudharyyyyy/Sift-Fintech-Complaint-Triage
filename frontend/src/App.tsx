import { useCallback, useEffect, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion, useScroll, useTransform } from 'framer-motion'
import { Activity, ArrowRight, CheckCircle2, Clock3, Database, List, ShieldCheck, Zap } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import type { MetricsData, SimulationData, TriageResult } from './types'
import { keywordFallback } from './utils'
import { ComposerPanel } from './components/ComposerPanel'
import { KpiTile } from './components/KpiTile'
import { QueuePanel } from './components/QueuePanel'
import { ResultCard } from './components/ResultCard'
import { SimulationPanel } from './components/SimulationPanel'
import { SideRays } from './components/SideRays'
import { UploadPanel } from './components/UploadPanel'

type TabId = 'triage' | 'queue' | 'simulate'

const tabs: { id: TabId; label: string; icon: typeof Zap }[] = [
  { id: 'triage', label: 'Triage desk', icon: Zap },
  { id: 'queue', label: 'Priority queue', icon: List },
  { id: 'simulate', label: 'Simulation', icon: Activity },
]

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>('triage')
  const [result, setResult] = useState<TriageResult | null>(null)
  const [apiOnline, setApiOnline] = useState<boolean | null>(null)
  const [metrics, setMetrics] = useState<MetricsData | null>(null)
  const [simulation, setSimulation] = useState<SimulationData | null>(null)
  const shouldReduceMotion = useReducedMotion()
  const { scrollY } = useScroll()
  const heroOffset = useTransform(scrollY, [0, 560], [0, 72])
  const heroOpacity = useTransform(scrollY, [0, 440], [1, 0.35])
  const activeIndex = tabs.findIndex((tab) => tab.id === activeTab)
  const selectOffsetTab = (offset: number) => setActiveTab(tabs[(activeIndex + offset + tabs.length) % tabs.length].id)

  const checkApi = useCallback(async () => {
    try {
      const response = await fetch('/health', { signal: AbortSignal.timeout(2000) })
      setApiOnline(response.ok)
    } catch {
      setApiOnline(false)
    }
  }, [])

  const fetchMetrics = useCallback(async () => {
    try {
      const response = await fetch('/metrics')
      if (response.ok) setMetrics(await response.json())
    } catch {
      setMetrics(null)
    }
  }, [])

  const fetchSimulation = useCallback(async () => {
    try {
      const response = await fetch('/simulate')
      if (response.ok) setSimulation(await response.json())
    } catch {
      setSimulation(null)
    }
  }, [])

  useEffect(() => {
    checkApi()
    fetchMetrics()
    fetchSimulation()
    const interval = setInterval(fetchMetrics, 10_000)
    return () => clearInterval(interval)
  }, [checkApi, fetchMetrics, fetchSimulation])

  useEffect(() => {
    if (activeTab === 'simulate' && !simulation) fetchSimulation()
  }, [activeTab, fetchSimulation, simulation])

  return (
    <div className="app-shell">
      <SideRays rayColor1="#fb4c4c" rayColor2="#7f1d1d" origin="top-right" speed={2.5} intensity={2} spread={2} density={5} sharpness={0.5} followMouse blend={0.6} tilt={0} falloff={1.6} glow={1} saturation={1} dust={0} mouseInfluence={0.5} intro lightMode={false} opacity={1} />
      <div className="site-content">
        <nav className="floating-nav split-nav" aria-label="Main navigation">
          <a className="flex items-center gap-3 text-white no-underline" href="#workspace">
            <span className="brand-mark" aria-hidden="true"><ShieldCheck className="h-5 w-5" /></span>
            <span>
              <span className="block text-lg font-semibold tracking-tight">Sift</span>
              <span className="caption-4 block text-zinc-400">Fintech complaint triage</span>
            </span>
          </a>
          <div className="nav-links split-nav-links" aria-label="Page sections">
            <a href="#features">Features</a>
            <a href="#response-policy">Response policy</a>
            <a href="#workspace">Triage desk</a>
            <a href="#workspace">Queue</a>
          </div>
          <div className="flex items-center gap-3">
            <Badge
              className={apiOnline === false
                ? 'border-red-400/30 bg-red-500/10 text-red-200'
                : 'border-emerald-400/30 bg-emerald-500/10 text-emerald-200'}
              variant="outline"
            >
              <span className={`status-dot ${apiOnline === false ? 'bg-red-400' : 'bg-emerald-400'}`} />
              {apiOnline === null ? 'Checking service' : apiOnline ? 'API connected' : 'Demo mode'}
            </Badge>
            {result && <Badge className="border-red-400/30 bg-red-500/10 text-red-200" variant="outline">{result.severity}</Badge>}
            <a className="nav-cta" href="#workspace">Open workspace</a>
          </div>
        </nav>

        <motion.section
          className="site-hero"
          id="top"
          style={shouldReduceMotion ? undefined : { opacity: heroOpacity, y: heroOffset }}
        >
          <p className="caption-4 text-red-200">COMPLAINT TRIAGE FOR FINTECH TEAMS</p>
          <h1 className="site-title text-red-signal text-balance">Route urgent complaints before they become costly.</h1>
          <p className="site-lead">Sift prioritizes fraud, security, and legal risk, sends uncertain cases to a person, and keeps simulated work auditable.</p>
          <div className="hero-actions">
            <a className="hero-cta" href="#workspace">Open triage desk</a>
            <a className="hero-link" href="#features">See how Sift works</a>
          </div>
          <p className="hero-fact">Critical complaints have a 1 hour response target.</p>
        </motion.section>

        <motion.section
          className="feature-section"
          id="features"
          aria-labelledby="features-title"
          initial={shouldReduceMotion ? false : { opacity: 0, y: 24 }}
          transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          viewport={{ once: true, amount: 0.2 }}
          whileInView={{ opacity: 1, y: 0 }}
        >
          <div>
            <p className="caption-4 text-red-300">BUILT FOR THE HIGH RISK CASES</p>
            <h2 className="heading-6 mt-2 text-white" id="features-title">One workspace for fast, explainable complaint handling.</h2>
          </div>
          <div className="feature-grid">
            <article><ShieldCheck className="h-5 w-5 text-red-300" /><h3>Safety first</h3><p>Hard rules protect fraud and legal risk recall before an item reaches the queue.</p></article>
            <article><Zap className="h-5 w-5 text-red-300" /><h3>Clear next steps</h3><p>Every severity has a reason, a route, and simulated actions that support agents can review.</p></article>
            <article><Database className="h-5 w-5 text-red-300" /><h3>Audit ready</h3><p>Overrides, approvals, and undo actions remain visible in the complaint history.</p></article>
          </div>
        </motion.section>

        <motion.div
          className="app-frame"
          initial={shouldReduceMotion ? false : { opacity: 0, y: 28 }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          viewport={{ once: true, amount: 0.08 }}
          whileInView={{ opacity: 1, y: 0 }}
        >

        <main className="content-wrap" id="workspace">
          <section className="workspace-hero" aria-labelledby="workspace-heading">
            <div>
              <p className="caption-4 mb-3 text-red-200">SIMULATED OPERATIONS WORKSPACE</p>
              <h1 className="heading-1 text-red-signal text-balance" id="workspace-heading">Move high risk complaints first.</h1>
              <p className="body-5 mt-4 text-pretty">Sift classifies severity, explains the decision, and records every simulated action for review.</p>
            </div>
            <div className="hidden items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-zinc-300 md:flex">
              <ShieldCheck className="h-4 w-4 text-red-300" />
              All actions are simulated
            </div>
          </section>

          <section className="kpi-grid" aria-label="Operational metrics">
            <KpiTile
              accent="text-red-600"
              icon={<Activity className="h-4 w-4" />}
              label="Critical wait"
              sub="Sift priority simulation"
              value={simulation ? `${simulation.sift_priority.avg_critical_wait_mean} min` : '—'}
            />
            <KpiTile
              accent="text-emerald-600"
              icon={<Zap className="h-4 w-4" />}
              label="Handled automatically"
              sub="Simulated no reply cases"
              value={simulation ? `${simulation.sift_priority.auto_handled_share_pct}%` : '—'}
            />
            <KpiTile
              accent="text-zinc-700"
              icon={<Database className="h-4 w-4" />}
              label="Complaints processed"
              sub={metrics ? `${metrics.overridden_count} recorded overrides` : 'Awaiting service'}
              value={metrics ? String(metrics.total_complaints) : '—'}
            />
          </section>

          <AnimatePresence>
            {apiOnline === false && (
              <motion.div
                animate={{ opacity: 1, y: 0 }}
                className="mb-6 rounded-xl border border-red-400/25 bg-red-500/10 px-4 py-3 text-sm text-red-100"
                exit={{ opacity: 0, y: -8 }}
                initial={{ opacity: 0, y: -8 }}
                role="status"
              >
                Demo mode is active. Triage uses local keyword rules until the API is available.
              </motion.div>
            )}
          </AnimatePresence>

          <div className="tabbar swipe-tabs" role="tablist" aria-label="Sift workspace views">
            {tabs.map(({ id, label, icon: Icon }) => (
              <button
                aria-controls={`${id}-panel`}
                aria-selected={activeTab === id}
                key={id}
                onClick={() => setActiveTab(id)}
                role="tab"
                type="button"
              >
              {activeTab === id && <motion.span className="tab-active-pill" layoutId="active-workspace-tab" transition={{ type: 'spring', stiffness: 380, damping: 30 }} />}
                <span className="inline-flex items-center gap-2"><Icon className="h-4 w-4" />{label}</span>
              </button>
            ))}
          </div>

          <AnimatePresence mode="wait">
            {activeTab === 'triage' && (
              <motion.section
                animate={{ opacity: 1, y: 0 }}
                aria-label="Triage desk"
                exit={{ opacity: 0, y: -8 }}
                id="triage-panel"
                initial={{ opacity: 0, y: 12 }}
                key="triage"
                drag={shouldReduceMotion ? false : 'x'}
                dragConstraints={{ left: 0, right: 0 }}
                dragElastic={0.12}
                onDragEnd={(_, info) => { if (Math.abs(info.offset.x) > 80) selectOffsetTab(info.offset.x > 0 ? -1 : 1) }}
                role="tabpanel"
                transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
              >
                <ComposerPanel apiOnline={apiOnline === true} fallback={keywordFallback} onResult={(nextResult) => { setResult(nextResult); fetchMetrics() }} />
                <div className="mt-6"><UploadPanel apiOnline={apiOnline === true} onSelectResult={(nextResult) => { setResult(nextResult); fetchMetrics() }} /></div>
                <AnimatePresence>
                  {result && (
                    <motion.div
                      animate={{ opacity: 1, y: 0 }}
                      className="mt-6"
                      exit={{ opacity: 0, y: -8 }}
                      initial={{ opacity: 0, y: 12 }}
                      key={result.id}
                      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                    >
                      <ResultCard onUpdate={fetchMetrics} result={result} />
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.section>
            )}

            {activeTab === 'queue' && (
              <motion.section animate={{ opacity: 1, y: 0 }} drag={shouldReduceMotion ? false : 'x'} dragConstraints={{ left: 0, right: 0 }} dragElastic={0.12} onDragEnd={(_, info) => { if (Math.abs(info.offset.x) > 80) selectOffsetTab(info.offset.x > 0 ? -1 : 1) }} exit={{ opacity: 0, y: -8 }} id="queue-panel" initial={{ opacity: 0, y: 12 }} key="queue" role="tabpanel" transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}>
                <QueuePanel />
              </motion.section>
            )}

            {activeTab === 'simulate' && (
              <motion.section animate={{ opacity: 1, y: 0 }} drag={shouldReduceMotion ? false : 'x'} dragConstraints={{ left: 0, right: 0 }} dragElastic={0.12} onDragEnd={(_, info) => { if (Math.abs(info.offset.x) > 80) selectOffsetTab(info.offset.x > 0 ? -1 : 1) }} exit={{ opacity: 0, y: -8 }} id="simulate-panel" initial={{ opacity: 0, y: 12 }} key="simulate" role="tabpanel" transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}>
                <SimulationPanel data={simulation} onRefresh={fetchSimulation} />
              </motion.section>
            )}
          </AnimatePresence>
        </main>
        </motion.div>

        <motion.section
          aria-labelledby="response-policy-title"
          className="response-section"
          id="response-policy"
          initial={shouldReduceMotion ? false : { opacity: 0, y: 24 }}
          transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          viewport={{ once: true, amount: 0.2 }}
          whileInView={{ opacity: 1, y: 0 }}
        >
          <div className="section-intro">
            <p className="caption-4 text-red-300">A CLEAR RESPONSE POLICY</p>
            <h2 className="section-title" id="response-policy-title">Every complaint has a defined next move.</h2>
            <p>Sift treats the highest-risk signal as the priority and explains why it chose that route.</p>
          </div>
          <div className="severity-grid">
            <article className="severity-card severity-critical"><span>Critical</span><strong>1 hour</strong><p>Money or safety at risk now, including fraud, account takeover, or legal exposure.</p></article>
            <article className="severity-card severity-high"><span>High</span><strong>24 hours</strong><p>Money is stuck, or a customer cannot access their account.</p></article>
            <article className="severity-card severity-medium"><span>Medium</span><strong>3 days</strong><p>Refunds, fees, missing cashback, and transaction issues that can wait.</p></article>
            <article className="severity-card severity-low"><span>Low</span><strong>5–7 days</strong><p>Questions, feedback, and routine issues that may be auto-closed safely.</p></article>
          </div>
          <div className="guardrail-row">
            <Clock3 className="h-5 w-5 text-red-300" />
            <p>Timers, routes, and acknowledgements are simulated. Risky account actions always wait for human approval.</p>
          </div>
        </motion.section>

        <motion.section
          aria-labelledby="closing-title"
          className="closing-section"
          initial={shouldReduceMotion ? false : { opacity: 0, y: 24 }}
          transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          viewport={{ once: true, amount: 0.2 }}
          whileInView={{ opacity: 1, y: 0 }}
        >
          <div>
            <p className="caption-4 text-red-200">TRIAGE WITH CLARITY</p>
            <h2 className="closing-title" id="closing-title">Let urgent complaints find the right team first.</h2>
            <p>Built for modern fintech support teams that need clear reasoning, safe escalation, and an audit trail for every decision.</p>
          </div>
          <a className="closing-cta" href="#workspace">Try the triage desk <ArrowRight className="h-4 w-4" /></a>
        </motion.section>

        <footer className="site-footer">
          <div className="footer-brand"><span className="brand-mark" aria-hidden="true"><ShieldCheck className="h-5 w-5" /></span><span>Sift</span></div>
          <p><CheckCircle2 className="h-4 w-4" /> Built for safer fintech complaint triage. Prototype experience — all automation is simulated.</p>
          <span>© 2026 Sift</span>
        </footer>
      </div>
    </div>
  )
}
