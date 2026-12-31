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
  const textareaRef = useRef(null)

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
    <div className="min-h-screen bg-[#FAF8F4] text-[#1C1B18]">
      <Header
        showBack={Boolean(analysis)}
        onBack={() => {
          setAnalysis(null)
          setActiveHighlight(null)
          setError('')
        }}
        onFocusInput={() => textareaRef.current?.focus()}
        onHowItWorks={() => {
          document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth' })
        }}
        summaryCounts={analysis?.summary_counts}
      />

      {analysis && (
        <div className="mx-auto max-w-6xl px-6 pt-4 sm:px-10">
          <div
            className={`rounded-lg border px-4 py-2 text-center text-xs font-medium ${
              highPriorityNeeded === 0
                ? 'border-[#B6DFC2] bg-[#CBEAD4]/55 text-[#164E2E]'
                : 'border-[#EBD694] bg-[#F9E49E]/45 text-[#5E4306]'
            }`}
          >
            {highPriorityNeeded === 0
              ? 'Ready to start'
              : `Not ready to start: ${highPriorityNeeded} high-priority ${
                  highPriorityNeeded === 1 ? 'answer' : 'answers'
                } needed`}
          </div>
        </div>
      )}

      {/* LANDING VIEW */}
      {!analysis ? (
        <main className="mx-auto max-w-6xl px-6 sm:px-10">
          {/* Hero two-column section */}
          <section className="grid grid-cols-1 items-start gap-12 border-b border-[#E5E1D8] py-14 lg:grid-cols-12 lg:py-16">
            <div className="lg:col-span-6 lg:pr-6">
              <h1 className="font-serif-editorial text-4xl leading-[1.1] font-semibold tracking-tight text-[#1C1B18] sm:text-5xl">
                Know what&apos;s agreed before you start building.
              </h1>
              <p className="mt-5 max-w-md text-base leading-relaxed text-[#6B665C]">
                Paste a client request. See what&apos;s confirmed, what&apos;s vague and what to ask.
              </p>
            </div>

            <div className="lg:col-span-6">
              <div className="rounded-xl border border-[#E5E1D8] bg-white p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <label
                    htmlFor="client-request-input"
                    className="text-xs font-semibold text-[#1C1B18]"
                  >
                    Client request
                  </label>

                  <div className="flex items-center gap-2">
                    {attachedFileName && (
                      <span className="inline-flex items-center gap-1 rounded border border-[#E5E1D8] bg-[#FAF8F4] px-2 py-0.5 text-[11px] font-medium text-[#1C1B18]">
                        {attachedFileName}
                        <button
                          type="button"
                          onClick={() => {
                            setAttachedFileName('')
                            setClientRequest('')
                          }}
                          className="text-[#6B665C] hover:text-[#1C1B18]"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={handlePasteClipboard}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-[#6B665C] transition hover:text-[#1C1B18]"
                    >
                      <ClipboardPaste className="h-3 w-3" />
                      Paste
                    </button>
                    <span className="text-[#D5D0C5]">·</span>
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-[#6B665C] transition hover:text-[#1C1B18]"
                    >
                      <Paperclip className="h-3 w-3" />
                      Attach file
                    </button>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".txt,.md,.csv,.eml,.json"
                      onChange={handleFileChange}
                      className="hidden"
                    />
                  </div>
                </div>

                <textarea
                  id="client-request-input"
                  ref={textareaRef}
                  rows={5}
                  value={clientRequest}
                  onChange={(e) => setClientRequest(e.target.value)}
                  placeholder="Paste the email or chat message here"
                  className="mt-2.5 w-full resize-none border-0 bg-transparent p-0 text-sm leading-relaxed text-[#1C1B18] placeholder:text-[#8E897E] focus:outline-none focus:ring-0"
                />

                {error && (
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-dashed border-[#C97B72] bg-[#FAF8F4] px-3.5 py-2.5 text-xs text-[#9E3C34]">
                    <div className="flex items-center gap-2">
                      <AlertCircle className="h-4 w-4 shrink-0" />
                      <span>
                        {error.toLowerCase().includes('api_key') ||
                        error.toLowerCase().includes('not configured')
                          ? 'No LLM API key is configured. Add LLM_API_KEY or try the sample request.'
                          : error}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      {(error.toLowerCase().includes('api_key') ||
                        error.toLowerCase().includes('not configured')) && (
                        <button
                          type="button"
                          onClick={handleTryDemo}
                          disabled={loading}
                          className="rounded-md bg-[#1C1B18] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#2F2D28]"
                        >
                          Try a sample
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => runAnalysis(null, false)}
                        disabled={loading}
                        className="inline-flex items-center gap-1 rounded-md border border-[#D5D0C5] bg-white px-2.5 py-1 text-xs font-medium text-[#1C1B18] hover:bg-[#F3EFE8]"
                      >
                        <RotateCcw className="h-3 w-3" />
                        Retry
                      </button>
                    </div>
                  </div>
                )}

                <div className="mt-5 flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => runAnalysis(null, false)}
                    className="inline-flex items-center gap-2 rounded-md bg-[#1C1B18] px-5 py-2.5 text-sm font-medium text-white transition hover:bg-[#2F2D28] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                    {loading ? 'Reviewing...' : 'Review this request'}
                  </button>

                  <button
                    type="button"
                    disabled={loading}
                    onClick={handleTryDemo}
                    className="rounded-md border border-[#D5D0C5] bg-white px-5 py-2.5 text-sm font-medium text-[#1C1B18] transition hover:bg-[#F3EFE8] disabled:opacity-60"
                  >
                    Try a sample
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* Editorial Example Breakdown & How It Works Section */}
          <section id="how-it-works" className="scroll-mt-6">
            <div className="grid grid-cols-1 items-start gap-12 border-b border-[#E5E1D8] py-14 lg:grid-cols-12">
              <div className="lg:col-span-6 lg:pr-6">
                <p className="font-serif-editorial text-xl font-medium text-[#1C1B18]">
                  A short request, marked up
                </p>

                <blockquote className="font-serif-editorial mt-5 text-2xl leading-snug font-medium text-[#1C1B18] sm:text-3xl">
                  &ldquo;Build a{' '}
                  <span className="rounded bg-[#F9E49E] px-1.5 py-0.5 text-[#1C1B18]">
                    modern
                  </span>{' '}
                  <span className="rounded bg-[#CBEAD4] px-1.5 py-0.5 text-[#1C1B18]">
                    website
                  </span>{' '}
                  <span className="rounded bg-[#F9E49E] px-1.5 py-0.5 text-[#1C1B18]">
                    quickly
                  </span>
                  &rdquo;
                </blockquote>

                <p className="mt-5 max-w-md text-xs leading-relaxed text-[#6B665C]">
                  We never fill in the gaps. If the client didn&apos;t say it, we mark it{' '}
                  <strong className="font-semibold text-[#1C1B18]">To be confirmed</strong>.
                </p>
              </div>

              <div className="divide-y divide-[#E5E1D8] lg:col-span-6">
                <div className="flex items-center gap-5 py-3.5 first:pt-1">
                  <span className="inline-flex w-20 shrink-0 justify-center rounded bg-[#CBEAD4] px-2.5 py-1 text-xs font-medium text-[#164E2E]">
                    Confirmed
                  </span>
                  <span className="text-sm text-[#1C1B18]">They want a website</span>
                </div>
                <div className="flex items-center gap-5 py-3.5">
                  <span className="inline-flex w-20 shrink-0 justify-center rounded bg-[#F9E49E] px-2.5 py-1 text-xs font-medium text-[#5E4306]">
                    Unclear
                  </span>
                  <span className="text-sm text-[#1C1B18]">
                    &ldquo;modern&rdquo;: which sites do they like?
                  </span>
                </div>
                <div className="flex items-center gap-5 py-3.5">
                  <span className="inline-flex w-20 shrink-0 justify-center rounded bg-[#F9E49E] px-2.5 py-1 text-xs font-medium text-[#5E4306]">
                    Unclear
                  </span>
                  <span className="text-sm text-[#1C1B18]">
                    &ldquo;quickly&rdquo;: what date do they need it by?
                  </span>
                </div>
                <div className="flex items-center gap-5 py-3.5">
                  <span className="inline-flex w-20 shrink-0 justify-center rounded border border-dashed border-[#C97B72] bg-white px-2.5 py-1 text-xs font-medium text-[#9E3C34]">
                    Missing
                  </span>
                  <span className="text-sm text-[#1C1B18]">
                    Number of pages, features, who provides the content
                  </span>
                </div>
              </div>
            </div>

            <div className="py-12">
              <p className="font-serif-editorial text-xl font-medium text-[#1C1B18]">
                How it works
              </p>
              <div className="mt-6 grid grid-cols-1 gap-8 sm:grid-cols-3">
                <div>
                  <span className="text-xs font-semibold text-[#8E897E]">01</span>
                  <h3 className="mt-1.5 text-sm font-semibold text-[#1C1B18]">
                    Paste the client message
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#6B665C]">
                    Drop in an email, WhatsApp chat, or text file. BriefReady extracts each
                    requirement across 10 project areas.
                  </p>
                </div>
                <div>
                  <span className="text-xs font-semibold text-[#8E897E]">02</span>
                  <h3 className="mt-1.5 text-sm font-semibold text-[#1C1B18]">
                    Every confirmed item needs a quote
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#6B665C]">
                    Deterministic code checks that each quote exists verbatim in the message.
                    AI suggestions stay separate and never sneak into scope.
                  </p>
                </div>
                <div>
                  <span className="text-xs font-semibold text-[#8E897E]">03</span>
                  <h3 className="mt-1.5 text-sm font-semibold text-[#1C1B18]">
                    Send questions &amp; copy the brief
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#6B665C]">
                    Copy a polite message for the client&apos;s open questions, record answers
                    inline, and export a clean brief built only from confirmed facts.
                  </p>
                </div>
              </div>
            </div>
          </section>
        </main>
      ) : (
        /* SPLIT-PANE WORKSPACE VIEW */
        <main className="mx-auto max-w-6xl px-6 py-6 sm:px-10">
          {analysis.contradictions && analysis.contradictions.length > 0 && (
            <div className="mb-5 rounded-xl border border-dashed border-[#C97B72] bg-white px-4 py-3 text-xs text-[#9E3C34]">
              <p className="font-semibold">Conflicts to Clarify</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[#1C1B18]">
                {analysis.contradictions.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
            {/* LEFT SIDE: Editorial Workspace Tabs + Active Tab Content */}
            <div className="space-y-4 lg:col-span-7">
              <div className="flex flex-wrap gap-1.5 rounded-xl border border-[#E5E1D8] bg-white p-1.5">
                {tabs.map((tab) => {
                  const Icon = tab.icon
                  const isActive = activeTab === tab.id
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium transition ${
                        isActive
                          ? 'bg-[#1C1B18] text-white'
                          : 'text-[#6B665C] hover:bg-[#FAF8F4] hover:text-[#1C1B18]'
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      <span>{tab.label}</span>
                      {tab.count !== null && (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                            isActive
                              ? 'bg-white/20 text-white'
                              : 'bg-[#FAF8F4] text-[#6B665C]'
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

              {activeTab === 'suggestions' &&
                (analysis.unsupported_suggestions && analysis.unsupported_suggestions.length > 0 ? (
                  <AssumptionGuard suggestions={analysis.unsupported_suggestions} />
                ) : (
                  <div className="rounded-xl border border-[#E5E1D8] bg-white p-8 text-center text-sm text-[#6B665C]">
                    No extra AI suggestions for this request.
                  </div>
                ))}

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
