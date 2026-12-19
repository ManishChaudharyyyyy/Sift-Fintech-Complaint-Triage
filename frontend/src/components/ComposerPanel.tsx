import { useRef, useState } from 'react'
import { Loader2, Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import type { TriageResult } from '../types'

const sampleChips = [
  { label: 'Fraud in Hindi', text: 'Mera account hack ho gaya, 25000 rupaye chale gaye bina meri permission ke. OTP bhi nahi aaya.' },
  { label: 'Legal threat', text: 'I am filing a complaint with RBI Ombudsman and will take legal action if my issue is not resolved in 24 hours.' },
  { label: 'Account blocked', text: 'My savings account has been frozen for 3 days. EMI payment failed due to this and I am getting penalty charges.' },
  { label: 'Fee dispute', text: 'I was charged ₹299 processing fee but no such charge was mentioned when I applied for the loan.' },
  { label: 'Low query', text: 'What are your customer support hours and how do I download my monthly account statement?' },
]

interface Props {
  apiOnline: boolean
  onResult: (result: TriageResult) => void
  fallback: (text: string) => TriageResult
}

export function ComposerPanel({ apiOnline, fallback, onResult }: Props) {
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const maxLength = 2000

  async function handleAnalyze() {
    if (!text.trim() || loading) return
    setLoading(true)
    try {
      if (!apiOnline) {
        await new Promise((resolve) => setTimeout(resolve, 450))
        onResult(fallback(text.trim()))
        return
      }
      const response = await fetch('/triage', {
        body: JSON.stringify({ text: text.trim() }),
        headers: { 'Content-Type': 'application/json' },
        method: 'POST',
      })
      if (!response.ok) throw new Error('Triage request failed')
      onResult(await response.json())
    } catch {
      onResult(fallback(text.trim()))
    } finally {
      setLoading(false)
    }
  }

  function selectSample(sample: string) {
    setText(sample)
    textareaRef.current?.focus()
  }

  return (
    <section className="app-panel p-4 sm:p-6" aria-labelledby="composer-title">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="caption-4 text-red-600">NEW COMPLAINT</p>
          <h2 className="heading-6 mt-1" id="composer-title">Review the complaint before it reaches the queue.</h2>
        </div>
        <span className="sift-chip bg-zinc-50 text-zinc-600">Text only · 2,000 characters</span>
      </div>

      <div className="mb-4 flex flex-wrap gap-2" aria-label="Complaint examples">
        {sampleChips.map((chip) => (
          <button
            className="rounded-lg border border-zinc-200 bg-white px-3 py-2 text-xs font-medium text-zinc-600 transition-transform duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-0.5 hover:border-red-300 hover:text-red-700 active:translate-y-px"
            key={chip.label}
            onClick={() => selectSample(chip.text)}
            type="button"
          >
            {chip.label}
          </button>
        ))}
      </div>

      <div className="relative">
        <Textarea
          className="min-h-40 resize-none border-zinc-200 bg-zinc-50 px-4 py-3 text-zinc-900 placeholder:text-zinc-400 focus-visible:border-red-400 focus-visible:ring-red-200"
          maxLength={maxLength}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) handleAnalyze() }}
          placeholder="Paste or type a customer complaint. Sift will explain the severity and keep every simulated action in the audit trail."
          ref={textareaRef}
          rows={6}
          value={text}
        />
        <span className={`absolute bottom-3 right-3 font-mono text-xs ${text.length > maxLength * 0.9 ? 'text-red-600' : 'text-zinc-400'}`}>{text.length}/{maxLength}</span>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <p className="caption-4 text-zinc-500">{apiOnline ? 'Model and safety rules are active.' : 'Local rules are active while the API is unavailable.'}</p>
        <Button
          className="button-md bg-zinc-900 px-4 text-white hover:bg-red-700"
          disabled={!text.trim() || loading}
          onClick={handleAnalyze}
          type="button"
        >
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          {loading ? 'Analyzing complaint' : 'Analyze complaint'}
        </Button>
      </div>
    </section>
  )
}
