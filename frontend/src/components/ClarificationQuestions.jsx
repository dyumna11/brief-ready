import { useState } from 'react'
import { Check, MessageSquareWarning } from 'lucide-react'

const PRIORITY_BADGES = {
  High: 'bg-rose-50 text-rose-700 ring-rose-200',
  Medium: 'bg-amber-50 text-amber-800 ring-amber-200',
  Low: 'bg-slate-100 text-slate-700 ring-slate-200',
}

export default function ClarificationQuestions({ questions, onAnswerQuestion }) {
  const [answers, setAnswers] = useState({})

  const handleChange = (id, value) => {
    setAnswers((prev) => ({ ...prev, [id]: value }))
  }

  const handleSubmit = (e, q) => {
    e.preventDefault()
    const val = (answers[q.id] || '').trim()
    if (!val) return
    onAnswerQuestion(q, val)
    setAnswers((prev) => {
      const next = { ...prev }
      delete next[q.id]
      return next
    })
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
          <MessageSquareWarning className="h-4 w-4" />
        </div>
        <h2 className="text-base font-semibold text-slate-900">
          Clarification Questions
        </h2>
      </div>

      {questions.length === 0 ? (
        <p className="mt-4 text-sm text-slate-600">
          No clarification questions needed.
        </p>
      ) : (
        <ol className="mt-4 space-y-2.5">
          {questions.map((q, idx) => {
            const isDateQuestion =
              q.parameter === 'Deadline' ||
              q.question.toLowerCase().includes('launch date')

            return (
              <li
                key={q.id}
                className="rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-bold text-slate-400">
                        #{idx + 1}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ${
                          PRIORITY_BADGES[q.priority] || PRIORITY_BADGES.Medium
                        }`}
                      >
                        {q.priority}
                      </span>
                      <span className="text-xs font-semibold text-indigo-700">
                        {q.parameter}
                      </span>
                    </div>
                    <p className="mt-1 text-sm font-medium text-slate-900">
                      {q.question}
                    </p>
                  </div>

                  <form
                    onSubmit={(e) => handleSubmit(e, q)}
                    className="flex shrink-0 items-center gap-2"
                  >
                    <input
                      type={isDateQuestion ? 'date' : 'text'}
                      value={answers[q.id] || ''}
                      onChange={(e) => handleChange(q.id, e.target.value)}
                      placeholder={isDateQuestion ? '' : 'Type answer...'}
                      className="w-48 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                    />
                    <button
                      type="submit"
                      disabled={!(answers[q.id] || '').trim()}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Save
                    </button>
                  </form>
                </div>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
