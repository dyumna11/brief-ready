import { useState } from 'react'
import { Check, Copy, Pencil } from 'lucide-react'

export function formatBriefAsMarkdown(brief) {
  const section = (title, items) => {
    if (!items || items.length === 0) return null
    return `## ${title}\n${items.map((item) => `- ${item}`).join('\n')}`
  }

  return [
    '# Project Brief',
    brief.project_overview ? brief.project_overview : null,
    section('Deliverables Checklist', brief.deliverables_checklist),
    section('Confirmed Requirements', brief.confirmed_requirements),
    section('Explicitly Excluded', brief.excluded_requirements),
    section('To Be Confirmed (Unclear)', brief.unclear_decisions),
    section('Missing Information', brief.missing_information),
    section('Questions for Client', brief.questions_for_client),
  ]
    .filter(Boolean)
    .join('\n\n')
}

function FormattedBriefView({ text }) {
  const lines = (text || '').split('\n')

  return (
    <div className="mt-4 space-y-2 text-sm leading-relaxed text-[#1C1B18]">
      {lines.map((line, idx) => {
        const trimmed = line.trim()
        if (!trimmed) return <div key={idx} className="h-1" />
        if (trimmed.startsWith('# ')) {
          return (
            <h3 key={idx} className="font-serif-editorial text-lg font-medium text-[#1C1B18]">
              {trimmed.slice(2)}
            </h3>
          )
        }
        if (trimmed.startsWith('## ')) {
          return (
            <h4
              key={idx}
              className="pt-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#6B665C]"
            >
              {trimmed.slice(3)}
            </h4>
          )
        }
        if (trimmed.startsWith('- [ ] ')) {
          return (
            <div key={idx} className="flex items-start gap-2.5 pl-1 text-xs text-[#1C1B18]">
              <span className="mt-0.5 inline-block h-3.5 w-3.5 shrink-0 rounded border border-[#B8B2A6] bg-white" />
              <span>{trimmed.slice(6)}</span>
            </div>
          )
        }
        if (trimmed.startsWith('- ')) {
          return (
            <div key={idx} className="flex items-start gap-2.5 pl-1 text-xs text-[#1C1B18]">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#8E897E]" />
              <span>{trimmed.slice(2)}</span>
            </div>
          )
        }
        return (
          <p key={idx} className="text-xs leading-6 text-[#1C1B18]">
            {trimmed}
          </p>
        )
      })}
    </div>
  )
}

export default function ProjectBriefCard({
  briefText,
  onChangeBriefText,
  hasPendingUpdate,
  onApplyPendingUpdate,
  onKeepManualEdits,
}) {
  const [copied, setCopied] = useState(false)
  const [isEditing, setIsEditing] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(briefText)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }

  return (
    <section className="rounded-xl border border-[#E5E1D8] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E1D8] pb-3.5">
        <h2 className="font-serif-editorial text-lg font-medium text-[#1C1B18]">
          Project brief
        </h2>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setIsEditing((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C5] bg-white px-3 py-1.5 text-xs font-medium text-[#1C1B18] transition hover:bg-[#F3EFE8]"
          >
            {isEditing ? (
              <>
                <Check className="h-3.5 w-3.5 text-[#164E2E]" />
                Done
              </>
            ) : (
              <>
                <Pencil className="h-3.5 w-3.5" />
                Edit
              </>
            )}
          </button>

          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#1C1B18] px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-[#2F2D28]"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                Copy Brief
              </>
            )}
          </button>
        </div>
      </div>

      {hasPendingUpdate && (
        <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#EBD694] bg-[#F9E49E]/40 px-3.5 py-2.5 text-xs text-[#5E4306]">
          <span>
            Requirements changed. Replace your manual brief edits with the updated brief?
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onApplyPendingUpdate}
              className="rounded-md bg-[#1C1B18] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#2F2D28]"
            >
              Update Brief
            </button>
            <button
              type="button"
              onClick={onKeepManualEdits}
              className="rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1 text-xs font-medium text-[#1C1B18] hover:bg-[#F3EFE8]"
            >
              Keep My Edits
            </button>
          </div>
        </div>
      )}

      {isEditing ? (
        <textarea
          rows={16}
          value={briefText}
          onChange={(e) => onChangeBriefText(e.target.value)}
          className="mt-4 w-full rounded-lg border border-[#D5D0C5] bg-[#FAF8F4] p-4 font-mono text-xs leading-relaxed text-[#1C1B18] focus:border-[#1C1B18] focus:bg-white focus:outline-none"
        />
      ) : (
        <FormattedBriefView text={briefText} />
      )}
    </section>
  )
}
