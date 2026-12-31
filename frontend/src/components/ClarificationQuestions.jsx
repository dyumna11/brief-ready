import { MessageSquareWarning } from 'lucide-react'

const PRIORITY_BADGES = {
  High: 'bg-rose-50 text-rose-700 ring-rose-200',
  Medium: 'bg-amber-50 text-amber-800 ring-amber-200',
  Low: 'bg-slate-100 text-slate-700 ring-slate-200',
}

export default function ClarificationQuestions({ questions }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
          <MessageSquareWarning className="h-4 w-4" />
        </div>
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Prioritised Clarification Questions
          </h2>
          <p className="text-xs text-slate-500">
            Targeted questions ordered by impact on scope, cost, timeline, and delivery expectations.
          </p>
        </div>
      </div>

      {questions.length === 0 ? (
        <p className="mt-4 text-sm text-slate-600">
          All relevant parameters are confirmed. No clarification questions needed.
        </p>
      ) : (
        <ol className="mt-4 space-y-3">
          {questions.map((q, idx) => (
            <li
              key={q.id}
              className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-bold text-slate-400">
                    #{idx + 1}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${
                      PRIORITY_BADGES[q.priority] || PRIORITY_BADGES.Medium
                    }`}
                  >
                    {q.priority} Priority
                  </span>
                  <span className="text-xs font-semibold text-indigo-700">
                    {q.parameter}
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {q.impact_areas.map((area) => (
                    <span
                      key={area}
                      className="rounded-md bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-slate-200"
                    >
                      {area}
                    </span>
                  ))}
                </div>
              </div>
              <p className="mt-2 text-sm font-medium text-slate-900">
                {q.question}
              </p>
              <p className="mt-1 text-xs text-slate-500">{q.rationale}</p>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
