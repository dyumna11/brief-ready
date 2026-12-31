import { useState } from 'react'
import { Check, ChevronDown, ChevronUp, Copy } from 'lucide-react'

const PRIORITY_BADGES = {
  High: 'border border-dashed border-[#C97B72] bg-white text-[#9E3C34]',
  Medium: 'bg-[#F9E49E] text-[#5E4306]',
  Low: 'bg-[#EFECE4] text-[#6B665C]',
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
    <section className="rounded-xl border border-[#E5E1D8] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E1D8] pb-3.5">
        <h2 className="font-serif-editorial text-lg font-medium text-[#1C1B18]">
          Clarification questions
        </h2>

        {questions.length > 0 && (
          <button
            type="button"
            onClick={handleCopyClientMessage}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C5] bg-white px-3 py-1.5 text-xs font-medium text-[#1C1B18] transition hover:bg-[#F3EFE8]"
          >
            {copiedMsg ? (
              <>
                <Check className="h-3.5 w-3.5 text-[#164E2E]" />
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
        <p className="mt-4 text-sm text-[#6B665C]">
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
                  className="rounded-lg border border-[#E5E1D8] bg-[#FAF8F4]/60 px-4 py-3"
                >
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold text-[#8E897E]">
                          #{idx + 1}
                        </span>
                        <span
                          className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                            PRIORITY_BADGES[q.priority] || PRIORITY_BADGES.Medium
                          }`}
                        >
                          {q.priority}
                        </span>
                        <span className="text-xs font-medium text-[#6B665C]">
                          {q.parameter}
                        </span>
                      </div>
                      <p className="mt-1.5 text-sm font-medium text-[#1C1B18]">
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
                        className="w-44 rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] placeholder:text-[#8E897E] focus:border-[#1C1B18] focus:outline-none"
                      />
                      {isDateQuestion && (
                        <input
                          type="date"
                          aria-label="Pick deadline date"
                          onChange={(e) => {
                            if (e.target.value) handleChange(q.id, e.target.value)
                          }}
                          className="w-9 cursor-pointer rounded-md border border-[#D5D0C5] bg-white px-1.5 py-1.5 text-xs text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                        />
                      )}
                      <button
                        type="submit"
                        disabled={!(answers[q.id] || '').trim()}
                        className="inline-flex items-center gap-1 rounded-md bg-[#1C1B18] px-2.5 py-1.5 text-xs font-medium text-white hover:bg-[#2F2D28] disabled:cursor-not-allowed disabled:opacity-45"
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
              className="mt-3 inline-flex items-center gap-1.5 rounded-md border border-[#D5D0C5] bg-white px-3 py-1.5 text-xs font-medium text-[#1C1B18] transition hover:bg-[#F3EFE8]"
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
