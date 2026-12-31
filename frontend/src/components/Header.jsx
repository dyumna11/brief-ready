import { ArrowLeft, ShieldCheck } from 'lucide-react'

export default function Header({ showBack, onBack, summaryCounts }) {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-xs">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight text-slate-900">
              BriefReady
            </span>
            <p className="text-[11px] font-medium text-slate-500">
              Clarity Before Commitment
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {summaryCounts && (
            <div className="hidden items-center gap-2 text-xs font-semibold sm:flex">
              <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-700 ring-1 ring-emerald-200">
                {summaryCounts.confirmed ?? 0} Confirmed
              </span>
              <span className="rounded-full bg-amber-50 px-2.5 py-1 text-amber-800 ring-1 ring-amber-200">
                {summaryCounts.unclear ?? 0} Unclear
              </span>
              <span className="rounded-full bg-rose-50 px-2.5 py-1 text-rose-700 ring-1 ring-rose-200">
                {summaryCounts.missing ?? 0} Missing
              </span>
            </div>
          )}

          {showBack && (
            <button
              type="button"
              onClick={onBack}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              New Request
            </button>
          )}
        </div>
      </div>
    </header>
  )
}
