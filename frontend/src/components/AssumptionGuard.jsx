import { AlertTriangle } from 'lucide-react'

export default function AssumptionGuard({ suggestions }) {
  return (
    <section className="rounded-xl border border-amber-200 bg-amber-50/40 p-6 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-100 text-amber-700">
            <AlertTriangle className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Assumption Guard
            </h2>
            <p className="text-xs text-slate-600">
              AI-suggested ideas kept strictly separate from client-stated requirements. They never enter the brief as Confirmed.
            </p>
          </div>
        </div>
        <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-900 ring-1 ring-amber-300">
          {suggestions.length} Isolated
        </span>
      </div>

      {suggestions.length === 0 ? (
        <p className="mt-4 text-sm text-slate-600">
          No unsupported AI suggestions were generated for this request.
        </p>
      ) : (
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
          {suggestions.map((item, idx) => (
            <div
              key={`${item.title}-${idx}`}
              className="rounded-xl border border-amber-200 bg-white p-4 shadow-2xs"
            >
              <span className="inline-block rounded-md bg-amber-100 px-2 py-0.5 text-[11px] font-bold tracking-wide text-amber-900">
                {item.label || 'UNSUPPORTED AI SUGGESTION'}
              </span>
              <h3 className="mt-2.5 text-sm font-semibold text-slate-900">
                {item.title}
              </h3>
              {(item.related_parameter || item.related_sub_requirement) && (
                <p className="mt-1 text-[11px] font-medium text-amber-800">
                  Relates to: {item.related_parameter || ''}
                  {item.related_sub_requirement ? ` — ${item.related_sub_requirement}` : ''}
                </p>
              )}
              <p className="mt-1 text-xs text-slate-600">{item.description}</p>
              <p className="mt-2 border-t border-slate-100 pt-2 text-[11px] text-slate-500">
                <span className="font-semibold text-slate-700">Why flagged:</span>{' '}
                {item.reason}
              </p>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
