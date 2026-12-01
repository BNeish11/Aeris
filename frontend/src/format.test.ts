import { describe, expect, it } from 'vitest'
import { formatIdentifier, formatValue, humanizeKey } from './format'

describe('human-readable formatting', () => {
  it('turns snake_case keys into sentence labels', () => {
    expect(humanizeKey('passenger_groups')).toBe('Passenger groups')
  })

  it('shortens long identifiers while keeping short ones intact', () => {
    expect(formatIdentifier('3f2b9c1e-8a4d-4e21-9b7f-0c1d2e3f4a5b')).toBe('3f2b9c1e…4a5b')
    expect(formatIdentifier('FLT-204')).toBe('FLT-204')
  })

  it('renders enum values, booleans, and empty values for people', () => {
    expect(formatValue('status', 'in_progress')).toBe('In progress')
    expect(formatValue('compliant', true)).toBe('Yes')
    expect(formatValue('notes', null)).toBe('—')
  })

  it('formats ISO timestamps and nested objects instead of raw strings', () => {
    expect(formatValue('detected_at', '2026-12-01T15:35:18Z')).not.toContain('T15:35')
    expect(formatValue('details', { crew_count: 4, hotel_rooms: 0 })).toBe('Crew count: 4 · Hotel rooms: 0')
    expect(formatValue('items', [1, 2, 3])).toBe('3 items')
  })
})
