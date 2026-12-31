import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ClipboardPaste,
  FileText,
  HelpCircle,
  Lightbulb,
  ListChecks,
  Loader2,
  Paperclip,
  RotateCcw,
  Sparkles,
  X,
} from 'lucide-react'
import { analyseClientRequest, fetchHealth, revalidateBrief } from './api'
import AssumptionGuard from './components/AssumptionGuard'
import ClarificationQuestions from './components/ClarificationQuestions'
import ClientRequestPanel from './components/ClientRequestPanel'
import Header from './components/Header'
import ProjectBriefCard, { formatBriefAsMarkdown } from './components/ProjectBriefCard'
import RequirementsTable from './components/RequirementsTable'

const FALLBACK_SAMPLE =
  'hey! can u make a site for my bakery, like 5 or 6 pages, with a menu and whatsapp button. my cousin will send pics. want it before diwali if possible'

function aggregateStatus(subs) {
  if (!subs || subs.length === 0) return 'Missing'
  const statuses = new Set(subs.map((s) => s.status))
  if (statuses.size === 1 && statuses.has('Confirmed')) return 'Confirmed'
  if (statuses.size === 1 && statuses.has('Missing')) return 'Missing'
  return 'Unclear'
}

export default function App() {
  const [clientRequest, setClientRequest] = useState('')
  const [attachedFileName, setAttachedFileName] = useState('')
  const [sampleRequest, setSampleRequest] = useState(FALLBACK_SAMPLE)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [briefText, setBriefText] = useState('')
  const [briefManuallyEdited, setBriefManuallyEdited] = useState(false)
  const [pendingBriefText, setPendingBriefText] = useState(null)
  const [activeTab, setActiveTab] = useState('requirements')
  const [activeHighlight, setActiveHighlight] = useState(null)

  const inFlightRef = useRef(false)
  const fileInputRef = useRef(null)

  useEffect(() => {
    fetchHealth()
      .then((data) => {
        if (data.demo_sample_request) {
          setSampleRequest(data.demo_sample_request)
        }
      })
      .catch(() => {})
  }, [])

  const runAnalysis = async (textOverride = null, forceDemo = false) => {
    if (inFlightRef.current || loading) return
    const textToAnalyse = (textOverride !== null ? textOverride : clientRequest).trim()
    setError('')
    if (!textToAnalyse) {
      setError('Paste a client request or attach a file first.')
      return
    }

    inFlightRef.current = true
    setLoading(true)
    try {
      const result = await analyseClientRequest(textToAnalyse, forceDemo)
      setAnalysis(result)
      setBriefText(formatBriefAsMarkdown(result.brief))
      setBriefManuallyEdited(false)
      setPendingBriefText(null)
      setActiveTab('requirements')
      setActiveHighlight(null)
    } catch (err) {
      setError(err.message || 'Analysis failed. Please retry.')
    } finally {
      inFlightRef.current = false
      setLoading(false)
    }
  }

  const handleTryDemo = async () => {
    setClientRequest(sampleRequest)
    setAttachedFileName('')
    await runAnalysis(sampleRequest, true)
  }

  const handlePasteClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text) {
        setClientRequest(text)
        setAttachedFileName('')
        setError('')
      }
    } catch {
      setError('Clipboard access blocked. Paste directly into the text box.')
    }
  }

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => {
      const content = typeof reader.result === 'string' ? reader.result : ''
      setClientRequest(content)
      setAttachedFileName(file.name)
      setError('')
    }
    reader.onerror = () => {
      setError('Could not read the selected file.')
    }
    reader.readAsText(file)
    e.target.value = ''
  }

  const applyRevalidation = async (updatedRequirements) => {
    if (!analysis) return
    try {
      const res = await revalidateBrief(
        analysis.original_request,
        updatedRequirements,
        analysis.contradictions,
        analysis.project_summary
      )
      setAnalysis({
        ...analysis,
        requirements: res.requirements,
        summary_counts: res.summary_counts,
        contradictions: res.contradictions,
        clarification_questions: res.clarification_questions,
      })
      const nextBriefText = formatBriefAsMarkdown(res.brief)
      if (briefManuallyEdited) {
        setPendingBriefText(nextBriefText)
      } else {
        setBriefText(nextBriefText)
      }
    } catch {
      const allItems = updatedRequirements.flatMap((r) => r.sub_requirements || [])
      const updatedCounts = {
        confirmed: allItems.filter((s) => s.status === 'Confirmed').length,
        unclear: allItems.filter((s) => s.status === 'Unclear').length,
        missing: allItems.filter((s) => s.status === 'Missing').length,
      }
      setAnalysis({
        ...analysis,
        requirements: updatedRequirements,
        summary_counts: updatedCounts,
      })
    }
  }

  const handleAddSubRequirement = async (parameter, newSub) => {
    if (!analysis) return
    const updatedRequirements = analysis.requirements.map((req) => {
      if (req.parameter !== parameter) return req
      const existing = (req.sub_requirements || []).filter(
        (s) => !(s.status === 'Missing' && s.description === 'Not mentioned')
      )
      const nextSubs = [...existing, newSub]
      return {
        ...req,
        sub_requirements: nextSubs,
        sub_summary: {
          confirmed: nextSubs.filter((s) => s.status === 'Confirmed').length,
          unclear: nextSubs.filter((s) => s.status === 'Unclear').length,
          missing: nextSubs.filter((s) => s.status === 'Missing').length,
        },
        status: aggregateStatus(nextSubs),
      }
    })
    await applyRevalidation(updatedRequirements)
  }

  const handleRemoveSubRequirement = async (parameter, subId) => {
    if (!analysis) return
    const updatedRequirements = analysis.requirements.map((req) => {
      if (req.parameter !== parameter) return req
      let remaining = (req.sub_requirements || []).filter((s) => s.id !== subId)
      if (remaining.length === 0) {
        remaining = [
          {
            id: `${req.parameter}-missing`,
            title: req.parameter,
            description: 'Not mentioned',
            status: 'Missing',
            supporting_quote: null,
            supporting_quotes: [],
            evidence_verified: true,
            validation_note: 'No supporting quote expected.',
            explanation: 'Removed by user.',
          },
        ]
      }
      return {
        ...req,
        sub_requirements: remaining,
        sub_summary: {
          confirmed: remaining.filter((s) => s.status === 'Confirmed').length,
          unclear: remaining.filter((s) => s.status === 'Unclear').length,
          missing: remaining.filter((s) => s.status === 'Missing').length,
        },
        status: aggregateStatus(remaining),
      }
    })
    await applyRevalidation(updatedRequirements)
  }

  const handleUpdateSubRequirement = async (parameter, subId, updatedSub) => {
    if (!analysis) return
    const updatedRequirements = analysis.requirements.map((req) => {
      if (req.parameter !== parameter) return req
      const updatedSubs = (req.sub_requirements || []).map((s) =>
        s.id === subId ? updatedSub : s
      )
      return {
        ...req,
        sub_requirements: updatedSubs,
        sub_summary: {
          confirmed: updatedSubs.filter((s) => s.status === 'Confirmed').length,
          unclear: updatedSubs.filter((s) => s.status === 'Unclear').length,
          missing: updatedSubs.filter((s) => s.status === 'Missing').length,
        },
        status: aggregateStatus(updatedSubs),
      }
    })
    await applyRevalidation(updatedRequirements)
  }

  const handleAnswerQuestion = async (question, answerText) => {
    if (!analysis) return
    const updatedRequirements = analysis.requirements.map((req) => {
      if (req.parameter !== question.parameter) return req
      const existing = req.sub_requirements || []
      const hasUnresolved = existing.some((s) => s.status !== 'Confirmed')
      let nextSubs
      if (hasUnresolved) {
        let updatedFirst = false
        nextSubs = existing.map((s) => {
          if (!updatedFirst && s.status !== 'Confirmed') {
            updatedFirst = true
            return {
              ...s,
              description: answerText,
              status: 'Confirmed',
              sourceQuote: null,
              supporting_quote: null,
              supporting_quotes: [],
              evidence_verified: true,
              user_approved: true,
              added_by_user: true,
              validation_note: 'Added by you.',
            }
          }
          return s
        })
      } else {
        nextSubs = [
          ...existing,
          {
            id: `ans-${Date.now()}`,
            title: question.parameter,
            description: answerText,
            status: 'Confirmed',
            sourceQuote: null,
            supporting_quote: null,
            supporting_quotes: [],
            evidence_verified: true,
            user_approved: true,
            added_by_user: true,
            validation_note: 'Added by you.',
            explanation: '',
          },
        ]
      }
      return {
        ...req,
        sub_requirements: nextSubs,
        sub_summary: {
          confirmed: nextSubs.filter((s) => s.status === 'Confirmed').length,
          unclear: nextSubs.filter((s) => s.status === 'Unclear').length,
          missing: nextSubs.filter((s) => s.status === 'Missing').length,
        },
        status: aggregateStatus(nextSubs),
      }
    })
    await applyRevalidation(updatedRequirements)
  }

  const handleSelectCardFromQuote = (cardId) => {
    setActiveTab('requirements')
    setActiveHighlight({ id: cardId })
    setTimeout(() => {
      const el = document.getElementById(`req-card-${cardId}`)
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      }
    }, 50)
  }

  const highPriorityNeeded = analysis
    ? (analysis.clarification_questions || []).filter((q) => q.priority === 'High').length
    : 0

  const tabs = analysis
    ? [
        {
          id: 'requirements',
          label: 'Requirements',
          icon: ListChecks,
          count: (analysis.requirements || []).reduce(
            (sum, r) => sum + (r.sub_requirements?.length || 0),
            0
          ),
        },
        {
          id: 'questions',
          label: 'Questions',
          icon: HelpCircle,
          count: analysis.clarification_questions?.length ?? 0,
        },
        {
          id: 'suggestions',
          label: 'AI Suggestions',
          icon: Lightbulb,
          count: analysis.unsupported_suggestions?.length ?? 0,
        },
        {
          id: 'brief',
          label: 'Project Brief',
          icon: FileText,
          count: null,
        },
      ]
    : []

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header
        showBack={Boolean(analysis)}
        onBack={() => {
          setAnalysis(null)
          setActiveHighlight(null)
          setError('')
        }}
        summaryCounts={analysis?.summary_counts}
      />

      {analysis && (
        <div
          className={`border-b px-4 py-2 text-center text-xs font-semibold ${
            highPriorityNeeded === 0
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-amber-200 bg-amber-50 text-amber-900'
          }`}
        >
          {highPriorityNeeded === 0
            ? 'Ready to start'
            : `Not ready to start: ${highPriorityNeeded} high-priority ${
                highPriorityNeeded === 1 ? 'answer' : 'answers'
              } needed`}
        </div>
      )}

      {/* LANDING VIEW */}
      {!analysis ? (
        <main className="mx-auto flex min-h-[calc(100vh-65px)] max-w-3xl flex-col justify-center px-4 py-12 sm:px-6">
          <div className="text-center">
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
              Turn any client message into a clear project brief.
            </h1>
            <p className="mt-2.5 text-sm text-slate-500">
              Paste an email, WhatsApp, or attach a file to extract requirements and open questions.
            </p>
          </div>

          <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handlePasteClipboard}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  <ClipboardPaste className="h-3.5 w-3.5" />
                  Paste Text
                </button>

                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  <Paperclip className="h-3.5 w-3.5" />
                  Attach File
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt,.md,.csv,.eml,.json"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </div>

              {attachedFileName && (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
                  {attachedFileName}
                  <button
                    type="button"
                    onClick={() => {
                      setAttachedFileName('')
                      setClientRequest('')
                    }}
                    className="hover:text-indigo-900"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              )}
            </div>

            <textarea
              rows={7}
              value={clientRequest}
              onChange={(e) => setClientRequest(e.target.value)}
              placeholder="Paste your client's project request here..."
              className="w-full rounded-xl border border-slate-300 bg-slate-50/50 p-4 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />

            {error && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
                <div className="flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>
                    {error.toLowerCase().includes('api_key') || error.toLowerCase().includes('not configured')
                      ? 'No LLM API key is configured. Add LLM_API_KEY in .env or try the built-in Demo sample.'
                      : error}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {(error.toLowerCase().includes('api_key') || error.toLowerCase().includes('not configured')) && (
                    <button
                      type="button"
                      onClick={handleTryDemo}
                      disabled={loading}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <Sparkles className="h-3 w-3" />
                      Try Demo Sample
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => runAnalysis(null, false)}
                    disabled={loading}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                  >
                    <RotateCcw className="h-3 w-3" />
                    Retry
                  </button>
                </div>
              </div>
            )}

            <div className="mt-4 flex flex-wrap items-center justify-end gap-3">
              <button
                type="button"
                disabled={loading}
                onClick={handleTryDemo}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
              >
                <Sparkles className="h-4 w-4 text-indigo-600" />
                Try Demo
              </button>

              <button
                type="button"
                disabled={loading}
                onClick={() => runAnalysis(null, false)}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                {loading ? 'Analysing...' : 'Analyse Request'}
              </button>
            </div>
          </section>
        </main>
      ) : (
        /* SPLIT-PANE WORKSPACE VIEW */
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          {analysis.contradictions && analysis.contradictions.length > 0 && (
            <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900">
              <p className="font-semibold">Conflicts to Clarify</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {analysis.contradictions.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
            {/* LEFT SIDE: Accessible Workspace Tabs + Active Tab Content */}
            <div className="space-y-4 lg:col-span-7">
              <div className="flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-1.5 shadow-xs">
                {tabs.map((tab) => {
                  const Icon = tab.icon
                  const isActive = activeTab === tab.id
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                        isActive
                          ? 'bg-indigo-600 text-white shadow-xs'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      <span>{tab.label}</span>
                      {tab.count !== null && (
                        <span
                          className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                            isActive
                              ? 'bg-white/20 text-white'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {tab.count}
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>

              {activeTab === 'requirements' && (
                <RequirementsTable
                  requirements={analysis.requirements}
                  originalRequest={analysis.original_request}
                  activeHighlightId={activeHighlight?.id}
                  onHighlight={setActiveHighlight}
                  onUpdateSubRequirement={handleUpdateSubRequirement}
                  onAddSubRequirement={handleAddSubRequirement}
                  onRemoveSubRequirement={handleRemoveSubRequirement}
                />
              )}

              {activeTab === 'questions' && (
                <ClarificationQuestions
                  questions={analysis.clarification_questions}
                  onAnswerQuestion={handleAnswerQuestion}
                />
              )}

              {activeTab === 'suggestions' && (
                analysis.unsupported_suggestions && analysis.unsupported_suggestions.length > 0 ? (
                  <AssumptionGuard suggestions={analysis.unsupported_suggestions} />
                ) : (
                  <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 shadow-xs">
                    No extra AI suggestions for this request.
                  </div>
                )
              )}

              {activeTab === 'brief' && (
                <ProjectBriefCard
                  briefText={briefText}
                  onChangeBriefText={(val) => {
                    setBriefText(val)
                    setBriefManuallyEdited(true)
                  }}
                  hasPendingUpdate={Boolean(pendingBriefText)}
                  onApplyPendingUpdate={() => {
                    if (pendingBriefText !== null) {
                      setBriefText(pendingBriefText)
                      setPendingBriefText(null)
                      setBriefManuallyEdited(false)
                    }
                  }}
                  onKeepManualEdits={() => setPendingBriefText(null)}
                />
              )}
            </div>

            {/* RIGHT SIDE: Sticky Client Request with Live Quote Highlighting */}
            <div className="lg:col-span-5 lg:sticky lg:top-6 lg:self-start">
              <ClientRequestPanel
                originalRequest={analysis.original_request}
                requirements={analysis.requirements}
                activeHighlight={activeHighlight}
                onSelectCard={handleSelectCardFromQuote}
              />
            </div>
          </div>
        </main>
      )}
    </div>
  )
}
