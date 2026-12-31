import { CheckCircle2, HelpCircle, AlertCircle } from 'lucide-react'

export default function SummaryCards({ counts }) {
  const cards = [
    {
      label: 'Confirmed',
      count: counts.confirmed ?? 0,
      description: 'Explicitly stated with verified client quote',
      icon: CheckCircle2,
      cardClass: 'border-emerald-200 bg-white',
      badgeClass: 'bg-emerald-50 text-emerald-700',
      countClass: 'text-emerald-700',
    },
    {
      label: 'Unclear',
      count: counts.unclear ?? 0,
      description: 'Mentioned by client, but vague or ambiguous',
      icon: HelpCircle,
      cardClass: 'border-amber-200 bg-white',
      badgeClass: 'bg-amber-50 text-amber-700',
      countClass: 'text-amber-700',
    },
    {
      label: 'Missing',
      count: counts.missing ?? 0,
      description: 'Relevant decision not mentioned in request',
      icon: AlertCircle,
      cardClass: 'border-rose-200 bg-white',
      badgeClass: 'bg-rose-50 text-rose-700',
      countClass: 'text-rose-700',
    },
  ]

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
      {cards.map((card) => {
        const Icon = card.icon
        return (
          <div
            key={card.label}
            className={`rounded-xl border p-5 shadow-xs ${card.cardClass}`}
          >
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-slate-700">
                {card.label}
              </span>
              <span className={`rounded-lg p-2 ${card.badgeClass}`}>
                <Icon className="h-4 w-4" />
              </span>
            </div>
            <p className={`mt-3 text-3xl font-bold tracking-tight ${card.countClass}`}>
              {card.count}
            </p>
            <p className="mt-1 text-xs text-slate-500">{card.description}</p>
          </div>
        )
      })}
    </div>
  )
}
