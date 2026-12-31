import { ArrowLeft } from 'lucide-react'

export default function Header({ showBack, onBack, onFocusInput, onHowItWorks, summaryCounts }) {
  return (
    <header className="bg-[#FAF8F4]">
      <div className="mx-auto max-w-6xl px-6 sm:px-10">
        <div className="flex items-center justify-between border-b border-[#E5E1D8] py-5">
          <button
            type="button"
            onClick={showBack ? onBack : onFocusInput}
            className="font-serif-editorial text-xl font-semibold tracking-tight text-[#1C1B18] transition hover:opacity-80"
          >
            BriefReady
          </button>

          <div className="flex items-center gap-3">
            {summaryCounts && (
              <div className="hidden items-center gap-2 text-xs font-medium sm:flex">
                <span className="rounded bg-[#CBEAD4] px-2.5 py-1 text-[#164E2E]">
                  {summaryCounts.confirmed ?? 0} Confirmed
                </span>
                <span className="rounded bg-[#F9E49E] px-2.5 py-1 text-[#5E4306]">
                  {summaryCounts.unclear ?? 0} Unclear
                </span>
                <span className="rounded border border-dashed border-[#C97B72] bg-white px-2.5 py-1 text-[#9E3C34]">
                  {summaryCounts.missing ?? 0} Missing
                </span>
              </div>
            )}

            {showBack ? (
              <button
                type="button"
                onClick={onBack}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#1C1B18] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#2F2D28]"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Review a request
              </button>
            ) : (
              <div className="flex items-center gap-5">
                <button
                  type="button"
                  onClick={onHowItWorks}
                  className="text-xs font-medium text-[#6B665C] transition hover:text-[#1C1B18]"
                >
                  How it works
                </button>
                <button
                  type="button"
                  onClick={onFocusInput}
                  className="rounded-md bg-[#1C1B18] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#2F2D28]"
                >
                  Review a request
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  )
}
