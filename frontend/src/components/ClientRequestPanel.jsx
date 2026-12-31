import { useEffect, useRef } from 'react'
import { FileText } from 'lucide-react'

function buildAllHighlightSegments(text, requirements, activeHighlightId) {
  if (!text) return [{ text: '', item: null }]

  const spans = []
  for (const req of requirements || []) {
    for (const sub of req.sub_requirements || []) {
      if (sub.status !== 'Confirmed' && sub.status !== 'Unclear') continue
      if (sub.added_by_user) continue
      const quotes =
        sub.supporting_quotes && sub.supporting_quotes.length > 0
          ? sub.supporting_quotes
          : sub.sourceQuote
            ? [sub.sourceQuote]
            : sub.supporting_quote
              ? [sub.supporting_quote]
              : []
      const cardId = `${req.parameter}::${sub.id}`
      for (const q of quotes) {
        if (!q) continue
        const start = text.indexOf(q)
        if (start !== -1) {
          spans.push({
            start,
            end: start + q.length,
            cardId,
            title: sub.title,
            status: sub.status,
            length: q.length,
          })
        }
      }
    }
  }

  if (spans.length === 0) {
    return [{ text, item: null }]
  }

  const boundarySet = new Set([0, text.length])
  for (const s of spans) {
    boundarySet.add(s.start)
    boundarySet.add(s.end)
  }
  const boundaries = Array.from(boundarySet).sort((a, b) => a - b)

  const segments = []
  for (let i = 0; i < boundaries.length - 1; i++) {
    const segStart = boundaries[i]
    const segEnd = boundaries[i + 1]
    if (segStart >= segEnd) continue

    const covering = spans.filter((s) => s.start <= segStart && s.end >= segEnd)
    if (covering.length === 0) {
      segments.push({ text: text.slice(segStart, segEnd), item: null })
      continue
    }

    // Resolve overlaps: prefer active card, then shorter/more specific span, then Confirmed over Unclear
    covering.sort((a, b) => {
      const aActive = a.cardId === activeHighlightId ? 0 : 1
      const bActive = b.cardId === activeHighlightId ? 0 : 1
      if (aActive !== bActive) return aActive - bActive
      if (a.length !== b.length) return a.length - b.length
      if (a.status !== b.status) return a.status === 'Confirmed' ? -1 : 1
      return 0
    })

    const winner = covering[0]
    const prev = segments[segments.length - 1]
    if (prev && prev.item && prev.item.cardId === winner.cardId) {
      prev.text += text.slice(segStart, segEnd)
    } else {
      segments.push({ text: text.slice(segStart, segEnd), item: winner })
    }
  }

  return segments
}

export default function ClientRequestPanel({
  originalRequest,
  requirements,
  activeHighlight,
  onSelectCard,
}) {
  const activeMarkRef = useRef(null)
  const segments = buildAllHighlightSegments(
    originalRequest || '',
    requirements,
    activeHighlight?.id
  )

  useEffect(() => {
    if (activeHighlight?.id && activeMarkRef.current) {
      activeMarkRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [activeHighlight?.id])

  let activeRefAssigned = false

  return (
    <aside className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            <FileText className="h-4 w-4" />
          </div>
          <h2 className="text-sm font-semibold text-slate-900">
            Client Request
          </h2>
        </div>

        {/* Legend (colour + underline style + symbol for accessibility) */}
        <div className="flex items-center gap-2 text-[11px] font-medium">
          <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-900 underline decoration-emerald-600 decoration-2 underline-offset-2">
            ✓ Confirmed
          </span>
          <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-amber-900 underline decoration-amber-600 decoration-dashed decoration-2 underline-offset-2">
            ? Unclear
          </span>
        </div>
      </div>

      <div className="mt-4 max-h-[calc(100vh-220px)] overflow-y-auto whitespace-pre-wrap text-sm leading-7 text-slate-700">
        {segments.map((seg, idx) => {
          if (!seg.item) {
            return <span key={idx}>{seg.text}</span>
          }

          const isActive = seg.item.cardId === activeHighlight?.id
          const isConfirmed = seg.item.status === 'Confirmed'
          const ref = isActive && !activeRefAssigned ? activeMarkRef : undefined
          if (ref) activeRefAssigned = true

          const styleClass = isConfirmed
            ? isActive
              ? 'bg-emerald-300/90 text-emerald-950 underline decoration-emerald-700 decoration-2 underline-offset-2 ring-2 ring-emerald-500/60'
              : 'bg-emerald-100/80 text-emerald-950 underline decoration-emerald-600 decoration-2 underline-offset-2 hover:bg-emerald-200/90'
            : isActive
              ? 'bg-amber-300/90 text-amber-950 underline decoration-amber-700 decoration-dashed decoration-2 underline-offset-2 ring-2 ring-amber-500/60'
              : 'bg-amber-100/80 text-amber-950 underline decoration-amber-600 decoration-dashed decoration-2 underline-offset-2 hover:bg-amber-200/90'

          return (
            <mark
              key={idx}
              ref={ref}
              role="button"
              tabIndex={0}
              title={`${seg.item.title} (${seg.item.status}) — click to view card`}
              aria-label={`${seg.item.status}: ${seg.item.title}`}
              onClick={() => onSelectCard && onSelectCard(seg.item.cardId)}
              onKeyDown={(e) => {
                if ((e.key === 'Enter' || e.key === ' ') && onSelectCard) {
                  e.preventDefault()
                  onSelectCard(seg.item.cardId)
                }
              }}
              className={`cursor-pointer rounded px-1 py-0.5 transition-colors ${styleClass}`}
            >
              {seg.text}
            </mark>
          )
        })}
      </div>
    </aside>
  )
}
