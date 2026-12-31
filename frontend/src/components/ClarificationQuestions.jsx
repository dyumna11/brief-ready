import { useState } from 'react'
import { Check, ChevronDown, ChevronUp, Copy, MessageSquareWarning } from 'lucide-react'

const PRIORITY_BADGES = {
  High: 'bg-rose-50 text-rose-700 ring-rose-200',
  Medium: 'bg-amber-50 text-amber-800 ring-amber-200',
  Low: 'bg-slate-100 text-slate-700 ring-slate-200',
}

export function buildClientQuestionsMessage(questions) {
  if (!questions || questions.length === 0) {
    return 'Hi! Everything looks clear and we are ready to get started.'
  }
  const lines = [
    'Hi! Thanks for sharing your project details. Before we get started, could you please clarify a few quick points?',
    '',
    ...questions.map((q, idx) => `${idx + 1}. ${q.question}`),
    '',
    'Once we have these details, we can finalise the scope and timeline. Thanks!',
  ]
  return lines.join('\n')
}

export default function ClarificationQuestions({ questions, onAnswerQuestion }) {
  const [answers, setAnswers] = useState({})
  const [copiedMsg, setCopiedMsg] = useState(false)
  const [showMore, setShowMore] = useState(false)

  const primaryQuestions = questions.slice(0, 5)
  const extraQuestions = questions.slice(5)
  const visibleQuestions = showMore ? questions : primaryQuestions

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

  const handleCopyClientMessage = async () => {
    if (!questions || questions.length === 0) return
    try {
      await navigator.clipboard.writeText(buildClientQuestionsMessage(questions))
      setCopiedMsg(true)
      setTimeout(() => setCopiedMsg(false), 2000)
    } catch {
      setCopiedMsg(false)
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <MessageSquareWarning className="h-4 w-4" />
          </div>
          <h2 className="text-base font-semibold text-slate-900">
            Clarification Questions
          </h2>
        </div>

        {questions.length > 0 && (
          <button
            type="button"
            onClick={handleCopyClientMessage}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            {copiedMsg ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" />
                Copied message
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                Copy message to client
              </>
            )}
          </button>
        )}
      </div>

      {questions.length === 0 ? (
        <p className="mt-4 text-sm text-slate-600">
          No clarification questions needed.
        </p>
      ) : (
        <>
          <ol className="mt-4 space-y-2.5">
            {visibleQuestions.map((q, idx) => {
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
                      className="flex shrink-0 flex-wrap items-center gap-1.5"
                    >
                      <input
                        type="text"
                        value={answers[q.id] || ''}
                        onChange={(e) => handleChange(q.id, e.target.value)}
                        placeholder={isDateQuestion ? 'Type text or pick date...' : 'Type answer...'}
                        className="w-44 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                      />
                      {isDateQuestion && (
                        <input
                          type="date"
                          aria-label="Pick deadline date"
                          onChange={(e) => {
                            if (e.target.value) handleChange(q.id, e.target.value)
                          }}
                          className="w-9 cursor-pointer rounded-lg border border-slate-300 bg-white px-1.5 py-1.5 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
                        />
                      )}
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

          {extraQuestions.length > 0 && (
            <button
              type="button"
              onClick={() => setShowMore((prev) => !prev)}
              className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              {showMore ? (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  Show fewer
                </>
              ) : (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  More questions ({extraQuestions.length})
                </>
              )}
            </button>
          )}
        </>
      )}
    </section>
  )
}
