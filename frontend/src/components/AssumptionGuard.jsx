import { Lightbulb } from 'lucide-react'

export default function AssumptionGuard({ suggestions }) {
  if (!suggestions || suggestions.length === 0) {
    return null
  }

  return (
    <section className="rounded-xl border border-amber-200 bg-amber-50/40 p-5 shadow-xs">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-100 text-amber-700">
          <Lightbulb className="h-4 w-4" />
        </div>
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            AI Suggestions (Not Requested)
          </h2>
          <p className="text-xs text-slate-500">
            Optional ideas not mentioned by the client.
          </p>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
        {suggestions.map((item, idx) => (
          <div
            key={`${item.title}-${idx}`}
            className="rounded-xl border border-amber-200/80 bg-white p-4 shadow-2xs"
          >
            <h3 className="text-sm font-semibold text-slate-900">
              {item.title}
            </h3>
            <p className="mt-1 text-xs text-slate-600">{item.description}</p>
            {item.reason && (
              <p className="mt-2 border-t border-slate-100 pt-1.5 text-[11px] text-slate-500">
                {item.reason}
              </p>
            )}
          </div>
        ))}
      </div>
    </section>
  )
}
