import { useEffect, useRef } from 'react'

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
    <aside className="rounded-xl border border-[#E5E1D8] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E1D8] pb-3.5">
        <h2 className="font-serif-editorial text-lg font-medium text-[#1C1B18]">
          Client request
        </h2>

        {/* Legend (colour + underline style + symbol for accessibility) */}
        <div className="flex items-center gap-2 text-[11px] font-medium">
          <span className="inline-flex items-center gap-1 rounded bg-[#CBEAD4] px-2 py-0.5 text-[#164E2E] underline decoration-[#164E2E]/60 decoration-1 underline-offset-2">
            ✓ Confirmed
          </span>
          <span className="inline-flex items-center gap-1 rounded bg-[#F9E49E] px-2 py-0.5 text-[#5E4306] underline decoration-[#5E4306]/60 decoration-dashed decoration-1 underline-offset-2">
            ? Unclear
          </span>
        </div>
      </div>

      <div className="mt-4 max-h-[calc(100vh-220px)] overflow-y-auto whitespace-pre-wrap text-sm leading-7 text-[#1C1B18]">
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
              ? 'bg-[#A9DDB8] text-[#164E2E] underline decoration-[#164E2E] decoration-2 underline-offset-2 ring-1 ring-[#164E2E]/40'
              : 'bg-[#CBEAD4] text-[#1C1B18] underline decoration-[#164E2E]/70 decoration-1 underline-offset-2 hover:bg-[#B8E2C4]'
            : isActive
              ? 'bg-[#F3D16A] text-[#5E4306] underline decoration-[#5E4306] decoration-dashed decoration-2 underline-offset-2 ring-1 ring-[#5E4306]/40'
              : 'bg-[#F9E49E] text-[#1C1B18] underline decoration-[#5E4306]/70 decoration-dashed decoration-1 underline-offset-2 hover:bg-[#F5DA82]'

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
