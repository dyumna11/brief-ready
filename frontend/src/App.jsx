import { useEffect, useRef, useState } from 'react'
import { AlertCircle, Loader2, RotateCcw, Sparkles } from 'lucide-react'
import { analyseClientRequest, fetchHealth, revalidateBrief } from './api'
import AssumptionGuard from './components/AssumptionGuard'
import ClarificationQuestions from './components/ClarificationQuestions'
import Header from './components/Header'
import ProjectBriefCard, { formatBriefAsMarkdown } from './components/ProjectBriefCard'
import RequirementsTable from './components/RequirementsTable'
import SummaryCards from './components/SummaryCards'

const FALLBACK_SAMPLE =
  'Build a modern e-commerce website for my clothing brand. It should have product pages and a shopping cart. Make it simple and deliver it ASAP. I will provide the images.'

function formatQuotes(r) {
  const quotes = r.supporting_quotes && r.supporting_quotes.length > 0
    ? r.supporting_quotes
    : r.supporting_quote
      ? [r.supporting_quote]
      : []
  return quotes.map((q) => `"${q}"`).join('; ')
}

function aggregateStatus(subs) {
  if (!subs || subs.length === 0) return 'Missing'
  const statuses = new Set(subs.map((s) => s.status))
  if (statuses.size === 1 && statuses.has('Confirmed')) return 'Confirmed'
  if (statuses.size === 1 && statuses.has('Missing')) return 'Missing'
  return 'Unclear'
}

function rebuildBriefFromState(projectSummary, requirements, questions, notice) {
  const confirmed = []
  const unclear = []
  const missing = []

  for (const r of requirements) {
    const subs = r.sub_requirements && r.sub_requirements.length > 0 ? r.sub_requirements : null
    if (subs) {
      for (const s of subs) {
        const qStr = formatQuotes(s)
        if (s.status === 'Confirmed') {
          confirmed.push(`${r.parameter} — ${s.title}: ${s.description} (Client quote: ${qStr})`)
        } else if (s.status === 'Unclear') {
          unclear.push(`${r.parameter} — ${s.title}: ${s.description} — ${s.explanation} (Client quote: ${qStr})`)
        } else {
          missing.push(`${r.parameter} — ${s.title}: ${s.explanation}`)
        }
      }
    } else if (r.status === 'Confirmed') {
      confirmed.push(`${r.parameter}: ${r.extracted_requirement} (Client quote: ${formatQuotes(r)})`)
    } else if (r.status === 'Unclear') {
      unclear.push(`${r.parameter}: ${r.extracted_requirement} — ${r.explanation} (Client quote: ${formatQuotes(r)})`)
    } else {
      missing.push(`${r.parameter}: ${r.explanation}`)
    }
  }

  const questionLines = questions.map(
    (q) => `[${q.priority}] (${q.parameter}) ${q.question}`
  )

  return formatBriefAsMarkdown({
    project_overview: projectSummary,
    confirmed_requirements: confirmed,
    unclear_decisions: unclear,
    missing_information: missing,
    questions_for_client: questionLines,
    human_review_notice: notice,
  })
}

export default function App() {
  const [clientRequest, setClientRequest] = useState('')
  const [sampleRequest, setSampleRequest] = useState(FALLBACK_SAMPLE)
  const [llmConfigured, setLlmConfigured] = useState(false)
  const [useDemo, setUseDemo] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [briefText, setBriefText] = useState('')
  const [resolvedHistory, setResolvedHistory] = useState([])
  const inFlightRef = useRef(false)

  useEffect(() => {
    fetchHealth()
      .then((data) => {
        setLlmConfigured(Boolean(data.llm_configured))
        setUseDemo(!data.llm_configured)
        if (data.demo_sample_request) {
          setSampleRequest(data.demo_sample_request)
        }
      })
      .catch(() => {
        // Backend may still be starting; keep fallback sample
      })
  }, [])

  const runAnalysis = async () => {
    if (inFlightRef.current || loading) return
    setError('')
    if (!clientRequest.trim()) {
      setError('Please paste a client project request before clicking Analyse Request.')
      return
    }

    inFlightRef.current = true
    setLoading(true)
    try {
      const result = await analyseClientRequest(clientRequest, useDemo)
      setAnalysis(result)
      setResolvedHistory([])
      setBriefText(formatBriefAsMarkdown(result.brief))
    } catch (err) {
      setError(err.message || 'Analysis failed. Please retry.')
    } finally {
      inFlightRef.current = false
      setLoading(false)
    }
  }

  const handleAnalyse = async (e) => {
    e.preventDefault()
    await runAnalysis()
  }

  const handleLoadSample = () => {
    setClientRequest(sampleRequest)
    setError('')
  }

  const applyRevalidation = async (updatedRequirements, acceptedIssue = null) => {
    if (!analysis) return
    try {
      const res = await revalidateBrief(
        analysis.original_request,
        updatedRequirements,
        analysis.contradictions,
        analysis.project_summary
      )
      if (acceptedIssue) {
        const stillPresent = (res.validation_issues || []).some(
          (i) => i.message === acceptedIssue.message
        )
        setResolvedHistory((prev) => [
          ...prev.filter((p) => p.id !== acceptedIssue.id),
          {
            ...acceptedIssue,
            state: stillPresent ? 'Accepted' : 'Resolved',
          },
        ])
      }
      setAnalysis({
        ...analysis,
        requirements: res.requirements,
        summary_counts: res.summary_counts,
        contradictions: res.contradictions,
        completeness_warnings: res.completeness_warnings,
        consistency_warnings: res.consistency_warnings,
        cross_parameter_recommendations: res.cross_parameter_recommendations,
        validation_issues: res.validation_issues,
        clarification_questions: res.clarification_questions,
      })
      setBriefText(formatBriefAsMarkdown(res.brief))
    } catch {
      // Fallback local summary update if backend revalidate fails
      const updatedCounts = {
        confirmed: updatedRequirements.filter((r) => r.status === 'Confirmed').length,
        unclear: updatedRequirements.filter((r) => r.status === 'Unclear').length,
        missing: updatedRequirements.filter((r) => r.status === 'Missing').length,
      }
      setAnalysis({
        ...analysis,
        requirements: updatedRequirements,
        summary_counts: updatedCounts,
      })
    }
  }

  const handleAcceptValidationIssue = async (issue) => {
    if (!analysis) return
    if (issue.category === 'cross_parameter' && issue.recommended_parameter) {
      await handleAcceptCrossParamMove({
        id: issue.id,
        sub_requirement_id: issue.sub_requirement_id,
        current_parameter: issue.parameter,
        recommended_parameter: issue.recommended_parameter,
      }, issue)
      return
    }
    if (issue.category === 'duplicate' && issue.merge_target_id) {
      const updatedRequirements = analysis.requirements.map((req) => {
        if (req.parameter !== issue.parameter) return req
        const removed = (req.sub_requirements || []).filter(
          (s) => s.id !== issue.sub_requirement_id
        )
        return { ...req, sub_requirements: removed }
      })
      await applyRevalidation(updatedRequirements, issue)
    }
  }

  const handleRejectValidationIssue = (issue) => {
    setResolvedHistory((prev) => [
      ...prev.filter((p) => p.id !== issue.id),
      { ...issue, state: 'Rejected' },
    ])
  }

  const handleAcceptCrossParamMove = async (rec, sourceIssue = null) => {
    if (!analysis) return

    let movedSub = null
    for (const req of analysis.requirements) {
      if (req.parameter === rec.current_parameter) {
        movedSub = (req.sub_requirements || []).find(
          (s) => s.id === rec.sub_requirement_id
        )
        break
      }
    }
    if (!movedSub) return

    const updatedRequirements = analysis.requirements.map((req) => {
      if (req.parameter === rec.current_parameter) {
        let remaining = (req.sub_requirements || []).filter(
          (s) => s.id !== rec.sub_requirement_id
        )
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
              validation_note: 'No supporting quote expected for Missing sub-requirement.',
              explanation: 'Sub-requirement moved to a more appropriate parameter.',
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
      }

      if (req.parameter === rec.recommended_parameter) {
        const existing = (req.sub_requirements || []).filter(
          (s) => !(s.status === 'Missing' && s.description === 'Not mentioned')
        )
        const nextSubs = [...existing, movedSub]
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
      }

      return req
    })

    await applyRevalidation(
      updatedRequirements,
      sourceIssue || {
        id: rec.id,
        category: 'cross_parameter',
        message: `Move '${rec.sub_requirement_title}' to ${rec.recommended_parameter}`,
      }
    )
  }

  const handleDismissCrossParamMove = (recId) => {
    if (!analysis) return
    setAnalysis({
      ...analysis,
      cross_parameter_recommendations: (
        analysis.cross_parameter_recommendations || []
      ).filter((r) => r.id !== recId),
    })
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
            validation_note: 'No supporting quote expected for Missing sub-requirement.',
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
              evidence_verified: true,
              user_approved: true,
              validation_note: 'Answered by user.',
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
            supporting_quote: null,
            supporting_quotes: [],
            evidence_verified: true,
            user_approved: true,
            validation_note: 'Answered by user.',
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

  const handleUpdateSubRequirement = async (parameter, subId, updatedSub) => {
    if (!analysis) return

    const updatedRequirements = analysis.requirements.map((req) => {
      if (req.parameter !== parameter) return req
      const updatedSubs = (req.sub_requirements || []).map((s) =>
        s.id === subId ? updatedSub : s
      )
      const subSummary = {
        confirmed: updatedSubs.filter((s) => s.status === 'Confirmed').length,
        unclear: updatedSubs.filter((s) => s.status === 'Unclear').length,
        missing: updatedSubs.filter((s) => s.status === 'Missing').length,
      }
      return {
        ...req,
        sub_requirements: updatedSubs,
        sub_summary: subSummary,
        status: aggregateStatus(updatedSubs),
      }
    })

    await applyRevalidation(updatedRequirements)
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header />

      <main className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6">
        {/* Main Input Section */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              Turn a client message into a clear project brief.
            </h1>

            <button
              type="button"
              onClick={handleLoadSample}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Try Sample
            </button>
          </div>

          <form onSubmit={handleAnalyse} className="mt-4 space-y-3">
            <textarea
              rows={5}
              value={clientRequest}
              onChange={(e) => setClientRequest(e.target.value)}
              placeholder="Paste your client's message here..."
              className="w-full rounded-xl border border-slate-300 bg-slate-50/50 p-4 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />

            {error && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                <div className="flex items-start gap-2">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
                <button
                  type="button"
                  onClick={runAnalysis}
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Retry Analysis
                </button>
              </div>
            )}

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={loading}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                {loading ? 'Analysing...' : 'Analyse Request'}
              </button>
            </div>
          </form>
        </section>

        {/* Analysis Dashboard */}
        {analysis && (
          <div className="space-y-8">

            {/* Contradictions Alert */}
            {analysis.contradictions && analysis.contradictions.length > 0 && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-900">
                <p className="font-semibold">Conflicts to Clarify</p>
                <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs">
                  {analysis.contradictions.map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* 3 Summary Cards */}
            <SummaryCards counts={analysis.summary_counts} />

            {/* Requirements Table */}
            <RequirementsTable
              requirements={analysis.requirements}
              originalRequest={analysis.original_request}
              onUpdateSubRequirement={handleUpdateSubRequirement}
              onAddSubRequirement={handleAddSubRequirement}
              onRemoveSubRequirement={handleRemoveSubRequirement}
            />

            {/* Assumption Guard */}
            <AssumptionGuard suggestions={analysis.unsupported_suggestions} />

            {/* Prioritised Clarification Questions */}
            <ClarificationQuestions
              questions={analysis.clarification_questions}
              onAnswerQuestion={handleAnswerQuestion}
            />

            {/* Editable Project Brief */}
            <ProjectBriefCard
              briefText={briefText}
              onChangeBriefText={setBriefText}
            />
          </div>
        )}
      </main>
    </div>
  )
}
