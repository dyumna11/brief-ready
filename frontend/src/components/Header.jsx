import { ShieldCheck } from 'lucide-react'

export default function Header({ llmConfigured, activeMode }) {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold tracking-tight text-slate-900">
                BriefReady
              </span>
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700 ring-1 ring-indigo-200/70">
                MVP
              </span>
            </div>
            <p className="text-xs font-medium text-slate-500">
              Clarity Before Commitment
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-medium ring-1 ${
              activeMode === 'llm' || llmConfigured
                ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                : 'bg-amber-50 text-amber-800 ring-amber-200'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                activeMode === 'llm' || llmConfigured
                  ? 'bg-emerald-500'
                  : 'bg-amber-500'
              }`}
            />
            {llmConfigured ? 'LLM API Ready' : 'Demo Mode Available'}
          </span>
        </div>
      </div>
    </header>
  )
}
