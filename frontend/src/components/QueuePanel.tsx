import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowDown, Inbox } from 'lucide-react'
import { SEVERITY_BG, type QueueItem } from '../types'

export function QueuePanel() {
  const [mode, setMode] = useState<'arrival' | 'priority'>('priority')
  const [items, setItems] = useState<QueueItem[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    fetch(`/queue?mode=${mode}`)
      .then(response => {
        if (!response.ok) throw new Error('Queue unavailable')
        return response.json()
      })
      .then(data => setItems(data.queue))
      .catch(() => setError('Could not load the queue'))
  }, [mode])

  return (
    <section className="app-panel p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <p className="caption-4 text-red-600">LIVE WORK</p>
          <h2 className="heading-6 mt-1 text-zinc-950">Priority queue</h2>
          <p className="text-xs text-zinc-500">{items.length} active records</p>
        </div>
        <div className="rounded-lg border border-zinc-200 bg-zinc-50 p-1">
          {(['arrival', 'priority'] as const).map(value => (
            <button
              key={value}
              onClick={() => setMode(value)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium ${mode === value ? 'bg-zinc-900 text-white' : 'text-zinc-500 hover:text-zinc-900'}`}
            >
              {value === 'arrival' ? 'Arrival' : 'Sift Priority'}
            </button>
          ))}
        </div>
      </div>

      {error ? (
        <p className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">{error}</p>
      ) : items.length === 0 ? (
          <div className="flex min-h-52 flex-col items-center justify-center text-zinc-500">
          <Inbox className="mb-2 h-6 w-6" />
          <p className="text-sm">No complaints in the queue</p>
        </div>
      ) : (
        <div className="space-y-2">
          {items.map((item, index) => (
            <motion.div
              layout
              key={item.id}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="grid grid-cols-[28px_76px_1fr_90px] items-center gap-3 rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-3"
            >
              <span className="font-mono text-xs text-zinc-500">{index + 1}</span>
              <span className={`w-fit rounded-md border px-2 py-1 text-xs ${SEVERITY_BG[item.severity]}`}>{item.severity}</span>
              <div className="min-w-0">
                <p className="truncate text-sm text-zinc-800">{item.raw_text}</p>
                <p className="font-mono text-xs text-zinc-500">{item.id}</p>
              </div>
              <span className="flex items-center justify-end gap-1 text-xs text-zinc-500">
                <ArrowDown className="h-3 w-3" /> {item.estimated_wait_min} min
              </span>
            </motion.div>
          ))}
        </div>
      )}
    </section>
  )
}
