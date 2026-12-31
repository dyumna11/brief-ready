import { useEffect, useRef } from 'react'
import { FileText } from 'lucide-react'

const HIGHLIGHT_CLASSES = {
  Confirmed: 'bg-emerald-200/80 text-emerald-950 ring-1 ring-emerald-400/60',
  Unclear: 'bg-amber-200/80 text-amber-950 ring-1 ring-amber-400/60',
  Missing: 'bg-rose-200/80 text-rose-950 ring-1 ring-rose-400/60',
}

function buildSegments(text, quotes) {
  if (!quotes || quotes.length === 0) {
    return [{ text, highlighted: false }]
  }

  const ranges = []
  for (const raw of quotes) {
    if (!raw) continue
    const idx = text.indexOf(raw)
    if (idx !== -1) {
      ranges.push([idx, idx + raw.length])
    }
  }

  if (ranges.length === 0) {
    return [{ text, highlighted: false }]
  }

  ranges.sort((a, b) => a[0] - b[0])
  const merged = []
  for (const [start, end] of ranges) {
    if (merged.length === 0 || start > merged[merged.length - 1][1]) {
      merged.push([start, end])
    } else {
      merged[merged.length - 1][1] = Math.max(merged[merged.length - 1][1], end)
    }
  }

  const segments = []
  let cursor = 0
  for (const [start, end] of merged) {
    if (start > cursor) {
      segments.push({ text: text.slice(cursor, start), highlighted: false })
    }
    segments.push({ text: text.slice(start, end), highlighted: true })
    cursor = end
  }
  if (cursor < text.length) {
    segments.push({ text: text.slice(cursor), highlighted: false })
  }
  return segments
}

export default function ClientRequestPanel({ originalRequest, activeHighlight }) {
  const firstMarkRef = useRef(null)
  const quotes = activeHighlight?.quotes || []
  const status = activeHighlight?.status || 'Confirmed'
  const segments = buildSegments(originalRequest || '', quotes)
  const highlightClass = HIGHLIGHT_CLASSES[status] || HIGHLIGHT_CLASSES.Confirmed

  useEffect(() => {
    if (activeHighlight?.id && firstMarkRef.current) {
      firstMarkRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [activeHighlight?.id])

  let markAssigned = false

  return (
    <aside className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:sticky lg:top-6">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            <FileText className="h-4 w-4" />
          </div>
          <h2 className="text-sm font-semibold text-slate-900">
            Client Request
          </h2>
        </div>

        {activeHighlight?.title ? (
          <span className="max-w-[180px] truncate rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700">
            {activeHighlight.title}
          </span>
        ) : (
          <span className="text-[11px] text-slate-400">
            Hover a requirement to highlight
          </span>
        )}
      </div>

      <div className="mt-4 max-h-[70vh] overflow-y-auto whitespace-pre-wrap text-sm leading-7 text-slate-700">
        {segments.map((seg, idx) => {
          if (seg.highlighted) {
            const ref = !markAssigned ? firstMarkRef : undefined
            markAssigned = true
            return (
              <mark
                key={idx}
                ref={ref}
                className={`rounded px-1 py-0.5 font-medium transition-colors ${highlightClass}`}
              >
                {seg.text}
              </mark>
            )
          }
          return <span key={idx}>{seg.text}</span>
        })}
      </div>
    </aside>
  )
}
