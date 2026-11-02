const dateFormatter = new Intl.DateTimeFormat('he-IL', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
})

const shortDateFormatter = new Intl.DateTimeFormat('he-IL', {
  day: 'numeric',
  month: 'short',
})

const currencyFormatter = new Intl.NumberFormat('he-IL', {
  style: 'currency',
  currency: 'ILS',
  maximumFractionDigits: 0,
})

function toDate(iso: string | null | undefined): Date | null {
  if (!iso) return null
  const date = new Date(iso.length <= 10 ? `${iso}T00:00:00` : iso)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDate(iso: string | null | undefined): string {
  const date = toDate(iso)
  return date ? dateFormatter.format(date) : '—'
}

export function formatDateRange(start: string | null | undefined, end: string | null | undefined): string {
  if (!start && !end) return '—'
  if (start && end) return `${formatDate(start)} – ${formatDate(end)}`
  return formatDate(start ?? end)
}

/** טווח קצר לתגיות, למשל "28 ביוני – 30 ביוני". */
export function formatDateRangeShort(start: string | null | undefined, end: string | null | undefined): string {
  const from = toDate(start)
  const to = toDate(end)
  if (!from && !to) return '—'
  if (from && to) return `${shortDateFormatter.format(from)} – ${dateFormatter.format(to)}`
  return dateFormatter.format((from ?? to) as Date)
}

export function formatPrice(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return '—'
  return currencyFormatter.format(amount)
}

/** מספר לילות בין שני תאריכים (0 אם חסר מידע). */
export function nightsBetween(start: string | null | undefined, end: string | null | undefined): number {
  const from = toDate(start)
  const to = toDate(end)
  if (!from || !to) return 0
  return Math.max(0, Math.round((to.getTime() - from.getTime()) / 86_400_000))
}

const PREFERENCE_LABELS: Record<string, string> = {
  SEA_VIEW: 'נוף לים',
  LOW_FLOOR: 'קומה נמוכה',
  HIGH_FLOOR: 'קומה גבוהה',
  ACCESSIBILITY: 'חדר מונגש',
  QUIET: 'שקט',
  BALCONY: 'מרפסת',
}

export function preferenceLabel(type: string): string {
  return PREFERENCE_LABELS[type] ?? type
}
