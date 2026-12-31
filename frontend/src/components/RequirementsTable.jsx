import { useState } from 'react'
import { Check, Pencil, ShieldAlert, X } from 'lucide-react'

const STATUS_STYLES = {
  Confirmed: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  Unclear: 'bg-amber-50 text-amber-800 ring-amber-200',
  Missing: 'bg-rose-50 text-rose-700 ring-rose-200',
}

export default function RequirementsTable({
  requirements,
  originalRequest,
  onUpdateSubRequirement,
}) {
  const [editingKey, setEditingKey] = useState(null) // `${parameter}::${subId}`
  const [draftText, setDraftText] = useState('')
  const [draftStatus, setDraftStatus] = useState('Unclear')
  const [draftQuote, setDraftQuote] = useState('')
  const [editError, setEditError] = useState('')

  const startEdit = (parameter, sub) => {
    setEditingKey(`${parameter}::${sub.id}`)
    setDraftText(sub.description)
    setDraftStatus(sub.status)
    const existingQuotes =
      sub.supporting_quotes && sub.supporting_quotes.length > 0
        ? sub.supporting_quotes
        : sub.supporting_quote
          ? [sub.supporting_quote]
          : []
    setDraftQuote(existingQuotes.join(' | '))
    setEditError('')
  }

  const cancelEdit = () => {
    setEditingKey(null)
    setEditError('')
  }

  const saveEdit = (parameter, sub) => {
    const quotes = draftQuote
      .split('|')
      .map((q) => q.trim())
      .filter(Boolean)

    if (draftStatus === 'Confirmed') {
      if (quotes.length === 0) {
        setEditError(
          'No supporting quote, no Confirmed. Paste an exact quote from the client request or choose Unclear/Missing.'
        )
        return
      }
      const invalid = quotes.find((q) => !originalRequest.includes(q))
      if (invalid) {
        setEditError(`Quote not found verbatim in original request: "${invalid}"`)
        return
      }
    }

    if (draftStatus === 'Unclear' && quotes.length > 0) {
      const invalid = quotes.find((q) => !originalRequest.includes(q))
      if (invalid) {
        setEditError(`Quote not found verbatim in original request: "${invalid}"`)
        return
      }
    }

    const finalQuotes = draftStatus === 'Missing' ? [] : quotes
    onUpdateSubRequirement(parameter, sub.id, {
      ...sub,
      description: draftText.trim() || 'Not mentioned',
      status: draftStatus,
      supporting_quote: finalQuotes[0] || null,
      supporting_quotes: finalQuotes,
      evidence_verified:
        draftStatus === 'Missing'
          ? true
          : finalQuotes.length > 0 && finalQuotes.every((q) => originalRequest.includes(q)),
      validation_note: 'Manually reviewed and updated by user.',
    })
    setEditingKey(null)
    setEditError('')
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="border-b border-slate-200 px-6 py-4">
        <h2 className="text-base font-semibold text-slate-900">
          Requirement Analysis (10 Parameters &amp; Atomic Sub-Requirements)
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Each sub-requirement has its own independent status and verbatim quote. Parameter badges show an aggregation of their sub-requirements.
        </p>
      </div>

      <div className="divide-y divide-slate-200">
        {requirements.map((req) => {
          const subs = req.sub_requirements || []
          const summary = req.sub_summary || {
            confirmed: subs.filter((s) => s.status === 'Confirmed').length,
            unclear: subs.filter((s) => s.status === 'Unclear').length,
            missing: subs.filter((s) => s.status === 'Missing').length,
          }

          return (
            <div key={req.parameter} className="p-6">
              {/* Parameter Header + Aggregate Summary */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <h3 className="text-sm font-bold text-slate-900">
                      {req.parameter}
                    </h3>
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${
                        STATUS_STYLES[req.status] || STATUS_STYLES.Missing
                      }`}
                    >
                      {req.status} (Aggregate)
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Sub-requirements summary: {summary.confirmed} Confirmed · {summary.unclear} Unclear · {summary.missing} Missing
                  </p>
                </div>
              </div>

              {/* Sub-Requirements List */}
              <div className="mt-4 space-y-2.5">
                {subs.map((sub) => {
                  const key = `${req.parameter}::${sub.id}`
                  const isEditing = editingKey === key
                  const quotes =
                    sub.supporting_quotes && sub.supporting_quotes.length > 0
                      ? sub.supporting_quotes
                      : sub.supporting_quote
                        ? [sub.supporting_quote]
                        : []

                  return (
                    <div
                      key={sub.id}
                      className="rounded-xl border border-slate-200 bg-slate-50/50 p-4"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-semibold text-slate-900">
                              {sub.title}
                            </span>
                            {isEditing ? (
                              <select
                                value={draftStatus}
                                onChange={(e) => setDraftStatus(e.target.value)}
                                className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-900 focus:border-indigo-500 focus:outline-none"
                              >
                                <option value="Confirmed">Confirmed</option>
                                <option value="Unclear">Unclear</option>
                                <option value="Missing">Missing</option>
                              </select>
                            ) : (
                              <span
                                className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ${
                                  STATUS_STYLES[sub.status] || STATUS_STYLES.Missing
                                }`}
                              >
                                {sub.status}
                              </span>
                            )}
                          </div>

                          {isEditing ? (
                            <div className="mt-2 space-y-2">
                              <textarea
                                rows={2}
                                value={draftText}
                                onChange={(e) => setDraftText(e.target.value)}
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                              />
                              <input
                                type="text"
                                value={draftQuote}
                                disabled={draftStatus === 'Missing'}
                                placeholder={
                                  draftStatus === 'Missing'
                                    ? 'No quote for Missing'
                                    : 'Exact quote(s) from request (separate multiple with |)...'
                                }
                                onChange={(e) => setDraftQuote(e.target.value)}
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 disabled:bg-slate-100 focus:border-indigo-500 focus:outline-none"
                              />
                              {editError && (
                                <p className="text-xs font-medium text-rose-600">
                                  {editError}
                                </p>
                              )}
                            </div>
                          ) : (
                            <>
                              <p className="mt-1 text-xs text-slate-700">
                                {sub.description}
                              </p>
                              {sub.explanation && (
                                <p className="mt-1 text-[11px] text-slate-500">
                                  {sub.explanation}
                                </p>
                              )}
                              {!sub.evidence_verified && (
                                <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-rose-600">
                                  <ShieldAlert className="h-3.5 w-3.5" />
                                  {sub.validation_note}
                                </p>
                              )}
                              {quotes.length > 0 && (
                                <div className="mt-2 space-y-1">
                                  {quotes.map((q, idx) => (
                                    <blockquote
                                      key={idx}
                                      className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs italic text-slate-700"
                                    >
                                      “{q}”
                                    </blockquote>
                                  ))}
                                </div>
                              )}
                            </>
                          )}
                        </div>

                        <div className="shrink-0">
                          {isEditing ? (
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => saveEdit(req.parameter, sub)}
                                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                              >
                                <Check className="h-3.5 w-3.5" />
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={cancelEdit}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                <X className="h-3.5 w-3.5" />
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <button
                              type="button"
                              onClick={() => startEdit(req.parameter, sub)}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                              Edit
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}
