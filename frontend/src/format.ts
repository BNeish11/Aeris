const ISO_DATETIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/
const IDENTIFIER_KEY = /(^id$|_id$|_key$|hash|snapshot|token)/i
const CURRENCY_KEY = /(cost|usd|budget|amount|price)/i
const PERCENT_KEY = /(percent|ratio|rate)$/i
const ENUM_KEY = /(status|outcome|severity|state|mode|environment|type|category|kind|source)$/i

export function humanizeKey(key: string): string {
  return capitalize(key.replace(/[_-]+/g, ' ').trim().toLowerCase())
}

export function formatNumber(value: number, options: Intl.NumberFormatOptions = {}): string {
  if (!Number.isFinite(value)) return '—'
  return value.toLocaleString(undefined, { maximumFractionDigits: 1, ...options })
}

export function formatDateTime(value: string | Date): string {
  const date = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatIdentifier(value: string): string {
  return value.length > 16 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value
}

export function formatValue(key: string, value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'number') {
    if (CURRENCY_KEY.test(key)) return formatNumber(value, { style: 'currency', currency: 'USD', maximumFractionDigits: 2 })
    if (PERCENT_KEY.test(key) && value >= 0 && value <= 1) return formatNumber(value, { style: 'percent', maximumFractionDigits: 1 })
    return formatNumber(value)
  }
  if (typeof value === 'string') {
    if (ISO_DATETIME.test(value) || key.endsWith('_at')) return formatDateTime(value)
    if (IDENTIFIER_KEY.test(key)) return formatIdentifier(value)
    if (ENUM_KEY.test(key) && !value.includes(' ')) return humanizeKey(value)
    return value
  }
  if (Array.isArray(value)) return `${value.length} ${value.length === 1 ? 'item' : 'items'}`
  if (typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>)
      .map(([nestedKey, nestedValue]) => `${humanizeKey(nestedKey)}: ${formatValue(nestedKey, nestedValue)}`)
      .join(' · ')
  }
  return String(value)
}

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
