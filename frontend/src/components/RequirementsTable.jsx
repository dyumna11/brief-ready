import { useState } from 'react'
import { Check, Pencil, Plus, ShieldAlert, ThumbsDown, ThumbsUp, X } from 'lucide-react'

const STATUS_STYLES = {
  Confirmed: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  Unclear: 'bg-amber-50 text-amber-800 ring-amber-200',
  Missing: 'bg-rose-50 text-rose-700 ring-rose-200',
}

export default function RequirementsTable({
  requirements,
  originalRequest,
  onUpdateSubRequirement,
  onAddSubRequirement,
  onRemoveSubRequirement,
}) {
  const [editingKey, setEditingKey] = useState(null)
  const [draftText, setDraftText] = useState('')
  const [draftStatus, setDraftStatus] = useState('Unclear')
  const [draftQuote, setDraftQuote] = useState('')
  const [editError, setEditError] = useState('')

  const [addingParam, setAddingParam] = useState(null)
  const [newTitle, setNewTitle] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [newStatus, setNewStatus] = useState('Confirmed')
  const [newQuote, setNewQuote] = useState('')
  const [addError, setAddError] = useState('')
  const [actionError, setActionError] = useState('')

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
    setActionError('')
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
        setEditError('Exact quote required for Confirmed.')
        return
      }
      const invalid = quotes.find((q) => !originalRequest.includes(q))
      if (invalid) {
        setEditError(`Quote not found verbatim: "${invalid}"`)
        return
      }
    }

    if (draftStatus === 'Unclear' && quotes.length > 0) {
      const invalid = quotes.find((q) => !originalRequest.includes(q))
      if (invalid) {
        setEditError(`Quote not found verbatim: "${invalid}"`)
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
      validation_note: 'Updated by user.',
    })
    setEditingKey(null)
    setEditError('')
  }

  const handleApprove = (parameter, sub) => {
    setActionError('')
    const quotes =
      sub.supporting_quotes && sub.supporting_quotes.length > 0
        ? sub.supporting_quotes
        : sub.supporting_quote
          ? [sub.supporting_quote]
          : []
    onUpdateSubRequirement(parameter, sub.id, {
      ...sub,
      status: 'Confirmed',
      supporting_quote: quotes[0] || null,
      supporting_quotes: quotes,
      evidence_verified: true,
      user_approved: true,
      validation_note: 'Approved by user.',
    })
  }

  const handleDisapprove = (parameter, sub) => {
    setActionError('')
    onRemoveSubRequirement(parameter, sub.id)
  }

  const startAdd = (parameter) => {
    setAddingParam(parameter)
    setNewTitle('')
    setNewDesc('')
    setNewStatus('Confirmed')
    setNewQuote('')
    setAddError('')
  }

  const saveAdd = (parameter) => {
    if (!newTitle.trim()) {
      setAddError('Title is required.')
      return
    }
    const quotes = newQuote
      .split('|')
      .map((q) => q.trim())
      .filter(Boolean)

    if (newStatus === 'Confirmed') {
      if (quotes.length === 0) {
        setAddError('Exact quote required for Confirmed.')
        return
      }
      const invalid = quotes.find((q) => !originalRequest.includes(q))
      if (invalid) {
        setAddError(`Quote not found verbatim: "${invalid}"`)
        return
      }
    }

    onAddSubRequirement(parameter, {
      id: `user-${Date.now()}`,
      title: newTitle.trim(),
      description: newDesc.trim() || newTitle.trim(),
      status: newStatus,
      supporting_quote: newStatus === 'Missing' ? null : quotes[0] || null,
      supporting_quotes: newStatus === 'Missing' ? [] : quotes,
      evidence_verified: true,
      validation_note: 'Added by user.',
      explanation: '',
    })
    setAddingParam(null)
    setAddError('')
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="border-b border-slate-200 px-6 py-4">
        <h2 className="text-base font-semibold text-slate-900">
          Extracted Requirements
        </h2>
        {actionError && (
          <p className="mt-1.5 text-xs font-medium text-rose-600">{actionError}</p>
        )}
      </div>

      <div className="divide-y divide-slate-200">
        {requirements.map((req) => {
          const subs = req.sub_requirements || []
          const isAdding = addingParam === req.parameter

          return (
            <div key={req.parameter} className="px-6 py-4">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <h3 className="text-sm font-semibold text-slate-900">
                    {req.parameter}
                  </h3>
                  <span
                    className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${
                      STATUS_STYLES[req.status] || STATUS_STYLES.Missing
                    }`}
                  >
                    {req.status}
                  </span>
                </div>

                <button
                  type="button"
                  onClick={() => startAdd(req.parameter)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add
                </button>
              </div>

              {isAdding && (
                <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/40 p-3 space-y-2">
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <input
                      type="text"
                      placeholder="Requirement title..."
                      value={newTitle}
                      onChange={(e) => setNewTitle(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
                    />
                    <select
                      value={newStatus}
                      onChange={(e) => setNewStatus(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
                    >
                      <option value="Confirmed">Confirmed</option>
                      <option value="Unclear">Unclear</option>
                      <option value="Missing">Missing</option>
                    </select>
                    <input
                      type="text"
                      disabled={newStatus === 'Missing'}
                      placeholder={newStatus === 'Missing' ? 'No quote' : 'Exact quote from request...'}
                      value={newQuote}
                      onChange={(e) => setNewQuote(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 disabled:bg-slate-100 focus:border-indigo-500 focus:outline-none"
                    />
                  </div>
                  <input
                    type="text"
                    placeholder="Description..."
                    value={newDesc}
                    onChange={(e) => setNewDesc(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
                  />
                  {addError && <p className="text-xs font-medium text-rose-600">{addError}</p>}
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => saveAdd(req.parameter)}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1 text-xs font-medium text-white hover:bg-indigo-700"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Save
                    </button>
                    <button
                      type="button"
                      onClick={() => setAddingParam(null)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <X className="h-3.5 w-3.5" />
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              <div className="mt-3 space-y-2">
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
                      className="rounded-xl border border-slate-200 bg-slate-50/50 px-4 py-3"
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
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
                              />
                              <input
                                type="text"
                                value={draftQuote}
                                disabled={draftStatus === 'Missing'}
                                placeholder={
                                  draftStatus === 'Missing'
                                    ? 'No quote'
                                    : 'Exact quote(s) separated by |...'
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
                              {sub.description &&
                                sub.description !== 'Not mentioned' &&
                                sub.description !== sub.title && (
                                  <p className="mt-1 text-xs text-slate-700">
                                    {sub.description}
                                  </p>
                                )}
                              {!sub.evidence_verified && (
                                <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-rose-600">
                                  <ShieldAlert className="h-3.5 w-3.5" />
                                  {sub.validation_note}
                                </p>
                              )}
                              {quotes.length > 0 && (
                                <div className="mt-1.5 space-y-1">
                                  {quotes.map((q, idx) => (
                                    <blockquote
                                      key={idx}
                                      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs italic text-slate-600"
                                    >
                                      “{q}”
                                    </blockquote>
                                  ))}
                                </div>
                              )}
                            </>
                          )}
                        </div>

                        <div className="flex shrink-0 items-center gap-1.5">
                          {isEditing ? (
                            <>
                              <button
                                type="button"
                                onClick={() => saveEdit(req.parameter, sub)}
                                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-indigo-700"
                              >
                                <Check className="h-3.5 w-3.5" />
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={cancelEdit}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                <X className="h-3.5 w-3.5" />
                                Cancel
                              </button>
                            </>
                          ) : (
                            <>
                              {sub.status !== 'Confirmed' && (
                                <button
                                  type="button"
                                  title="Approve as Confirmed"
                                  onClick={() => handleApprove(req.parameter, sub)}
                                  className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
                                >
                                  <ThumbsUp className="h-3 w-3" />
                                  Approve
                                </button>
                              )}
                              <button
                                type="button"
                                title="Disapprove / Remove"
                                onClick={() => handleDisapprove(req.parameter, sub)}
                                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100"
                              >
                                <ThumbsDown className="h-3 w-3" />
                                Disapprove
                              </button>
                              <button
                                type="button"
                                onClick={() => startEdit(req.parameter, sub)}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                <Pencil className="h-3 w-3" />
                                Edit
                              </button>
                            </>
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
