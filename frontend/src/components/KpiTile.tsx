import { motion } from 'framer-motion'
import type { ReactNode } from 'react'

interface Props {
  label: string
  value: string
  sub: string
  icon: ReactNode
  accent: string
}

export function KpiTile({ label, value, sub, icon, accent }: Props) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="app-panel p-5"
    >
      <div className={`flex items-center gap-1.5 mb-2 ${accent}`}>
        {icon}
        <span className="caption-4 text-zinc-500">{label}</span>
      </div>
      <div className="mt-1 text-2xl font-semibold text-zinc-950 tabular-nums">{value}</div>
      <div className="caption-4 mt-1 text-zinc-500">{sub}</div>
    </motion.div>
  )
}
