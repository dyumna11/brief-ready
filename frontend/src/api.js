const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`)
  if (!res.ok) {
    throw new Error('Unable to reach BriefReady backend.')
  }
  return res.json()
}

export async function analyseClientRequest(clientRequest, useDemo = false) {
  const res = await fetch(`${API_BASE}/analyse`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      client_request: clientRequest,
      use_demo: useDemo,
    }),
  })

  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`)
  }
  return data
}

export async function regenerateQuestions(clientRequest, requirements, contradictions = []) {
  const res = await fetch(`${API_BASE}/generate-questions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      client_request: clientRequest,
      requirements,
      contradictions,
    }),
  })
  if (!res.ok) {
    throw new Error('Failed to refresh clarification questions.')
  }
  return res.json()
}

export async function revalidateBrief(clientRequest, requirements, contradictions = [], projectSummary = '') {
  const res = await fetch(`${API_BASE}/revalidate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      client_request: clientRequest,
      requirements,
      contradictions,
      project_summary: projectSummary,
    }),
  })
  if (!res.ok) {
    throw new Error('Failed to revalidate requirements.')
  }
  return res.json()
}
