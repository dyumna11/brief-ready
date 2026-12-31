import { useState } from 'react'
import { Check, Copy, FileText } from 'lucide-react'

export function formatBriefAsMarkdown(brief) {
  const section = (title, items) => {
    if (!items || items.length === 0) return null
    return `## ${title}\n${items.map((item) => `- ${item}`).join('\n')}`
  }

  return [
    '# Project Brief',
    brief.project_overview ? `\n${brief.project_overview}` : null,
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

export default function ProjectBriefCard({
  briefText,
  onChangeBriefText,
  hasPendingUpdate,
  onApplyPendingUpdate,
  onKeepManualEdits,
}) {
  const [copied, setCopied] = useState(false)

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
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <FileText className="h-4 w-4" />
          </div>
          <h2 className="text-base font-semibold text-slate-900">
            Project Brief
          </h2>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700"
        >
          {copied ? (
            <>
              <Check className="h-4 w-4" />
              Copied
            </>
          ) : (
            <>
              <Copy className="h-4 w-4" />
              Copy Brief
            </>
          )}
        </button>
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

      <textarea
        rows={14}
        value={briefText}
        onChange={(e) => onChangeBriefText(e.target.value)}
        className="mt-4 w-full rounded-xl border border-slate-200 bg-slate-50/70 p-4 font-mono text-xs leading-relaxed text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
      />
    </section>
  )
}
