import { useState } from 'react'
import { Check, Copy, FileText, Pencil } from 'lucide-react'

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
    <div className="mt-4 space-y-2 text-sm leading-relaxed text-slate-700">
      {lines.map((line, idx) => {
        const trimmed = line.trim()
        if (!trimmed) return <div key={idx} className="h-1" />
        if (trimmed.startsWith('# ')) {
          return (
            <h3 key={idx} className="text-base font-bold text-slate-900">
              {trimmed.slice(2)}
            </h3>
          )
        }
        if (trimmed.startsWith('## ')) {
          return (
            <h4
              key={idx}
              className="pt-2 text-xs font-bold uppercase tracking-wide text-indigo-700"
            >
              {trimmed.slice(3)}
            </h4>
          )
        }
        if (trimmed.startsWith('- [ ] ')) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1 text-xs text-slate-800">
              <span className="mt-0.5 inline-block h-3.5 w-3.5 shrink-0 rounded border border-slate-400 bg-white" />
              <span>{trimmed.slice(6)}</span>
            </div>
          )
        }
        if (trimmed.startsWith('- ')) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1 text-xs text-slate-700">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
              <span>{trimmed.slice(2)}</span>
            </div>
          )
        }
        return (
          <p key={idx} className="text-xs leading-6 text-slate-700">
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
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <FileText className="h-4 w-4" />
          </div>
          <h2 className="text-base font-semibold text-slate-900">
            Project Brief
          </h2>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setIsEditing((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            {isEditing ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" />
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
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700"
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
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950">
          <span>
            Requirements changed. Replace your manual brief edits with the updated brief?
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onApplyPendingUpdate}
              className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Update Brief
            </button>
            <button
              type="button"
              onClick={onKeepManualEdits}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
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
          className="mt-4 w-full rounded-xl border border-slate-300 bg-slate-50/70 p-4 font-mono text-xs leading-relaxed text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
        />
      ) : (
        <FormattedBriefView text={briefText} />
      )}
    </section>
  )
}
