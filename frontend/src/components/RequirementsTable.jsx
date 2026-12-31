import { useState } from 'react'
import { Check, Pencil, Plus, ShieldAlert, ThumbsDown, UserCheck, X } from 'lucide-react'

const STATUS_STYLES = {
  Confirmed: 'bg-[#CBEAD4] text-[#164E2E]',
  Unclear: 'bg-[#F9E49E] text-[#5E4306]',
  Missing: 'border border-dashed border-[#C97B72] bg-white text-[#9E3C34]',
}

export default function RequirementsTable({
  requirements,
  originalRequest,
  activeHighlightId,
  onHighlight,
  onUpdateSubRequirement,
  onAddSubRequirement,
  onRemoveSubRequirement,
}) {
  const [editingKey, setEditingKey] = useState(null)
  const [draftText, setDraftText] = useState('')
  const [draftStatus, setDraftStatus] = useState('Unclear')
  const [draftQuote, setDraftQuote] = useState('')
  const [editError, setEditError] = useState('')

  const [answeringKey, setAnsweringKey] = useState(null)
  const [answerText, setAnswerText] = useState('')
  const [answerError, setAnswerError] = useState('')

  const [addingParam, setAddingParam] = useState(null)
  const [newTitle, setNewTitle] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [newStatus, setNewStatus] = useState('Confirmed')
  const [addError, setAddError] = useState('')

  const getQuotes = (sub) => {
    if (sub.added_by_user) return []
    if (sub.supporting_quotes && sub.supporting_quotes.length > 0) return sub.supporting_quotes
    if (sub.sourceQuote) return [sub.sourceQuote]
    if (sub.supporting_quote) return [sub.supporting_quote]
    return []
  }

  const startEdit = (parameter, sub) => {
    setAnsweringKey(null)
    setEditingKey(`${parameter}::${sub.id}`)
    setDraftText(sub.description)
    setDraftStatus(sub.status)
    setDraftQuote(getQuotes(sub).join(' | '))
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

    if ((draftStatus === 'Confirmed' || draftStatus === 'Unclear') && !sub.added_by_user) {
      if (quotes.length === 0) {
        setEditError('An exact sourceQuote from the request is required.')
        return
      }
      const invalid = quotes.find((q) => !originalRequest.includes(q))
      if (invalid) {
        setEditError(`Quote not found verbatim: "${invalid}"`)
        return
      }
    }

    const finalQuotes = draftStatus === 'Missing' || sub.added_by_user ? [] : quotes
    onUpdateSubRequirement(parameter, sub.id, {
      ...sub,
      description: draftText.trim() || 'Not mentioned',
      status: draftStatus,
      sourceQuote: finalQuotes[0] || null,
      supporting_quote: finalQuotes[0] || null,
      supporting_quotes: finalQuotes,
      evidence_verified: true,
      user_approved: draftStatus === 'Confirmed',
      validation_note: sub.added_by_user ? 'Added by you.' : 'Updated by user.',
    })
    setEditingKey(null)
    setEditError('')
  }

  const startAnswerMissing = (parameter, sub) => {
    setEditingKey(null)
    setAnsweringKey(`${parameter}::${sub.id}`)
    setAnswerText('')
    setAnswerError('')
  }

  const saveAnswerMissing = (parameter, sub) => {
    if (!answerText.trim()) {
      setAnswerError('Please enter an answer.')
      return
    }
    onUpdateSubRequirement(parameter, sub.id, {
      ...sub,
      description: answerText.trim(),
      status: 'Confirmed',
      sourceQuote: null,
      supporting_quote: null,
      supporting_quotes: [],
      evidence_verified: true,
      user_approved: true,
      added_by_user: true,
      validation_note: 'Added by you.',
    })
    setAnsweringKey(null)
    setAnswerText('')
    setAnswerError('')
  }

  const startAdd = (parameter) => {
    setAddingParam(parameter)
    setNewTitle('')
    setNewDesc('')
    setNewStatus('Confirmed')
    setAddError('')
  }

  const saveAdd = (parameter) => {
    if (!newTitle.trim() || !newDesc.trim()) {
      setAddError('Both title and value are required.')
      return
    }
    onAddSubRequirement(parameter, {
      id: `user-${Date.now()}`,
      title: newTitle.trim(),
      description: newDesc.trim(),
      status: newStatus,
      sourceQuote: null,
      supporting_quote: null,
      supporting_quotes: [],
      evidence_verified: true,
      user_approved: newStatus === 'Confirmed',
      added_by_user: true,
      validation_note: 'Added by you.',
      explanation: '',
    })
    setAddingParam(null)
    setAddError('')
  }

  return (
    <section className="rounded-xl border border-[#E5E1D8] bg-white">
      <div className="divide-y divide-[#E5E1D8]">
        {requirements.map((req) => {
          const subs = req.sub_requirements || []
          const isAdding = addingParam === req.parameter

          return (
            <div key={req.parameter} className="px-6 py-4">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <h3 className="font-serif-editorial text-base font-medium text-[#1C1B18]">
                    {req.parameter}
                  </h3>
                  <span
                    className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-medium ${
                      STATUS_STYLES[req.status] || STATUS_STYLES.Missing
                    }`}
                  >
                    {req.status}
                  </span>
                </div>

                <button
                  type="button"
                  onClick={() => startAdd(req.parameter)}
                  className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1 text-xs font-medium text-[#1C1B18] transition hover:bg-[#F3EFE8]"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add
                </button>
              </div>

              {isAdding && (
                <div className="mt-3 space-y-2 rounded-lg border border-[#E5E1D8] bg-[#FAF8F4] p-3">
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <input
                      type="text"
                      placeholder="Item title..."
                      value={newTitle}
                      onChange={(e) => setNewTitle(e.target.value)}
                      className="rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                    />
                    <select
                      value={newStatus}
                      onChange={(e) => setNewStatus(e.target.value)}
                      className="rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                    >
                      <option value="Confirmed">Confirmed</option>
                      <option value="Unclear">Unclear</option>
                    </select>
                  </div>
                  <input
                    type="text"
                    placeholder="Actual value (e.g., ₹40,000 or June 15)..."
                    value={newDesc}
                    onChange={(e) => setNewDesc(e.target.value)}
                    className="w-full rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                  />
                  {addError && <p className="text-xs font-medium text-[#9E3C34]">{addError}</p>}
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => saveAdd(req.parameter)}
                      className="inline-flex items-center gap-1 rounded-md bg-[#1C1B18] px-3 py-1 text-xs font-medium text-white hover:bg-[#2F2D28]"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Save
                    </button>
                    <button
                      type="button"
                      onClick={() => setAddingParam(null)}
                      className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-3 py-1 text-xs font-medium text-[#1C1B18] hover:bg-[#F3EFE8]"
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
                  const isAnswering = answeringKey === key
                  const quotes = getQuotes(sub)
                  const hasQuotes = quotes.length > 0
                  const isHighlighted = activeHighlightId === key

                  const triggerHighlight = () => {
                    if (hasQuotes && onHighlight) {
                      onHighlight({
                        id: key,
                        title: sub.title,
                        status: sub.status,
                        quotes,
                      })
                    }
                  }

                  return (
                    <div
                      key={sub.id}
                      id={`req-card-${key}`}
                      onMouseEnter={triggerHighlight}
                      onClick={triggerHighlight}
                      className={`rounded-lg border px-3.5 py-2.5 transition ${
                        isHighlighted
                          ? 'border-[#1C1B18]/40 bg-[#FAF8F4]'
                          : 'border-[#E5E1D8] bg-[#FAF8F4]/55 hover:border-[#D5D0C5]'
                      } ${hasQuotes ? 'cursor-pointer' : ''}`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2.5">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-semibold text-[#1C1B18]">
                              {sub.title}
                            </span>
                            {isEditing ? (
                              <select
                                value={draftStatus}
                                onChange={(e) => setDraftStatus(e.target.value)}
                                className="rounded-md border border-[#D5D0C5] bg-white px-2 py-1 text-xs font-medium text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                              >
                                <option value="Confirmed">Confirmed</option>
                                <option value="Unclear">Unclear</option>
                                <option value="Missing">Missing</option>
                              </select>
                            ) : (
                              <span
                                className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-medium ${
                                  STATUS_STYLES[sub.status] || STATUS_STYLES.Missing
                                }`}
                              >
                                {sub.status}
                              </span>
                            )}
                            {sub.added_by_user && (
                              <span className="inline-flex items-center gap-1 rounded border border-[#D5D0C5] bg-white px-2 py-0.5 text-[10px] font-medium text-[#6B665C]">
                                <UserCheck className="h-3 w-3" />
                                Added by you
                              </span>
                            )}
                          </div>

                          {isEditing ? (
                            <div className="mt-2 space-y-2" onClick={(e) => e.stopPropagation()}>
                              <textarea
                                rows={2}
                                value={draftText}
                                onChange={(e) => setDraftText(e.target.value)}
                                className="w-full rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                              />
                              {!sub.added_by_user && (
                                <input
                                  type="text"
                                  value={draftQuote}
                                  disabled={draftStatus === 'Missing'}
                                  placeholder={
                                    draftStatus === 'Missing'
                                      ? 'No quote'
                                      : 'Exact sourceQuote from request...'
                                  }
                                  onChange={(e) => setDraftQuote(e.target.value)}
                                  className="w-full rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] disabled:bg-[#F3EFE8] focus:border-[#1C1B18] focus:outline-none"
                                />
                              )}
                              {editError && (
                                <p className="text-xs font-medium text-[#9E3C34]">{editError}</p>
                              )}
                            </div>
                          ) : isAnswering ? (
                            <div className="mt-2 space-y-2" onClick={(e) => e.stopPropagation()}>
                              <input
                                type="text"
                                autoFocus
                                value={answerText}
                                onChange={(e) => setAnswerText(e.target.value)}
                                placeholder="Enter answer (required)..."
                                className="w-full rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1.5 text-xs text-[#1C1B18] focus:border-[#1C1B18] focus:outline-none"
                              />
                              {answerError && (
                                <p className="text-xs font-medium text-[#9E3C34]">{answerError}</p>
                              )}
                              <div className="flex items-center gap-1.5">
                                <button
                                  type="button"
                                  onClick={() => saveAnswerMissing(req.parameter, sub)}
                                  className="inline-flex items-center gap-1 rounded-md bg-[#1C1B18] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#2F2D28]"
                                >
                                  <Check className="h-3.5 w-3.5" />
                                  Save Answer
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setAnsweringKey(null)}
                                  className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1 text-xs font-medium text-[#1C1B18] hover:bg-[#F3EFE8]"
                                >
                                  <X className="h-3.5 w-3.5" />
                                  Cancel
                                </button>
                              </div>
                            </div>
                          ) : (
                            <>
                              {sub.description &&
                                sub.description !== 'Not mentioned' &&
                                sub.description !== sub.title && (
                                  <p className="mt-1 text-xs font-medium text-[#1C1B18]">
                                    {sub.description}
                                  </p>
                                )}
                              {!sub.evidence_verified && (
                                <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-[#9E3C34]">
                                  <ShieldAlert className="h-3.5 w-3.5" />
                                  {sub.validation_note}
                                </p>
                              )}
                              {!sub.added_by_user && hasQuotes && (
                                <p className="mt-1.5 rounded border border-[#E5E1D8] bg-white px-2.5 py-1 text-[11px] italic text-[#6B665C]">
                                  “{quotes.join('” · “')}”
                                </p>
                              )}
                            </>
                          )}
                        </div>

                        <div
                          className="flex shrink-0 items-center gap-1.5"
                          onClick={(e) => e.stopPropagation()}
                        >
                          {isEditing ? (
                            <>
                              <button
                                type="button"
                                onClick={() => saveEdit(req.parameter, sub)}
                                className="inline-flex items-center gap-1 rounded-md bg-[#1C1B18] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#2F2D28]"
                              >
                                <Check className="h-3.5 w-3.5" />
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={cancelEdit}
                                className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1 text-xs font-medium text-[#1C1B18] hover:bg-[#F3EFE8]"
                              >
                                <X className="h-3.5 w-3.5" />
                                Cancel
                              </button>
                            </>
                          ) : isAnswering ? null : (
                            <>
                              {sub.status === 'Missing' ? (
                                <button
                                  type="button"
                                  onClick={() => startAnswerMissing(req.parameter, sub)}
                                  className="inline-flex items-center gap-1 rounded-md bg-[#1C1B18] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[#2F2D28]"
                                >
                                  <Plus className="h-3 w-3" />
                                  Add answer
                                </button>
                              ) : sub.status === 'Unclear' ? (
                                <button
                                  type="button"
                                  onClick={() => startAnswerMissing(req.parameter, sub)}
                                  className="inline-flex items-center gap-1 rounded-md bg-[#1C1B18] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[#2F2D28]"
                                >
                                  <Check className="h-3 w-3" />
                                  Set final answer
                                </button>
                              ) : null}
                              <button
                                type="button"
                                title={sub.status === 'Missing' ? 'Not needed' : 'Disapprove'}
                                onClick={() => onRemoveSubRequirement(req.parameter, sub.id)}
                                className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-2 py-1 text-[11px] font-medium text-[#6B665C] transition hover:border-[#C97B72] hover:text-[#9E3C34]"
                              >
                                <ThumbsDown className="h-3 w-3" />
                                {sub.status === 'Missing' ? 'Not needed' : 'Disapprove'}
                              </button>
                              <button
                                type="button"
                                title="Edit"
                                onClick={() => startEdit(req.parameter, sub)}
                                className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-2 py-1 text-[11px] font-medium text-[#6B665C] transition hover:bg-[#F3EFE8] hover:text-[#1C1B18]"
                              >
                                <Pencil className="h-3 w-3" />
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
