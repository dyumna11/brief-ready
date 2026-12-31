import { useState } from 'react'
import { Check, Copy, FileText } from 'lucide-react'

export function formatBriefAsMarkdown(brief) {
  const section = (title, items) => {
    if (!items || items.length === 0) {
      return `## ${title}\n- None\n`
    }
    return `## ${title}\n${items.map((item) => `- ${item}`).join('\n')}\n`
  }

  return [
    '# Project Brief (Draft — Subject to Client Confirmation)',
    '',
    '## Project Overview',
    brief.project_overview || '',
    '',
    section('Confirmed Requirements', brief.confirmed_requirements),
    section('Unclear Decisions', brief.unclear_decisions),
    section('Missing Information', brief.missing_information),
    section('Questions for the Client', brief.questions_for_client),
    '---',
    `Note: ${brief.human_review_notice}`,
  ].join('\n')
}

export default function ProjectBriefCard({ briefText, onChangeBriefText }) {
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
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <FileText className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Generated Project Brief (Editable)
            </h2>
            <p className="text-xs text-slate-500">
              Draft brief for scoping and client alignment — not a legally binding agreement.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700"
        >
          {copied ? (
            <>
              <Check className="h-4 w-4" />
              Copied Brief
            </>
          ) : (
            <>
              <Copy className="h-4 w-4" />
              Copy Brief
            </>
          )}
        </button>
      </div>

      <textarea
        rows={18}
        value={briefText}
        onChange={(e) => onChangeBriefText(e.target.value)}
        className="mt-4 w-full rounded-xl border border-slate-300 bg-slate-50/70 p-4 font-mono text-xs leading-relaxed text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
      />
    </section>
  )
}
