export default function AssumptionGuard({ suggestions }) {
  if (!suggestions || suggestions.length === 0) {
    return null
  }

  return (
    <section className="rounded-xl border border-[#E5E1D8] bg-white p-6">
      <div className="border-b border-[#E5E1D8] pb-3.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="font-serif-editorial text-lg font-medium text-[#1C1B18]">
            AI Suggestions
          </h2>
          <span className="rounded bg-[#F9E49E] px-2 py-0.5 text-[11px] font-medium text-[#5E4306]">
            Not requested
          </span>
        </div>
        <p className="mt-1 text-xs text-[#6B665C]">
          Optional ideas not mentioned by the client. Kept separate from confirmed requirements.
        </p>
      </div>

      <div className="mt-4 divide-y divide-[#E5E1D8]">
        {suggestions.map((item, idx) => (
          <div key={`${item.title}-${idx}`} className="py-4 first:pt-1 last:pb-1">
            <h3 className="text-sm font-semibold text-[#1C1B18]">{item.title}</h3>
            <p className="mt-1 text-xs leading-relaxed text-[#6B665C]">
              {item.description}
            </p>
            {item.reason && (
              <p className="mt-1.5 text-[11px] text-[#8E897E]">{item.reason}</p>
            )}
          </div>
        ))}
      </div>
    </section>
  )
}
