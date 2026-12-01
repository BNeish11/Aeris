import { describe, expect, it, vi } from 'vitest'
import { approveRecovery, getOverview, previewCommand, resetScenario } from './dashboard'

const response = (payload: unknown) => ({ ok: true, json: async () => payload })

describe('dashboard API boundary', () => {
  it('scopes overview reads to the selected environment', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response({ meta: { environment: 'test' } }))
    vi.stubGlobal('fetch', fetchMock)

    await getOverview('test')

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/overview?environment=test'),
      expect.objectContaining({ credentials: 'include' }),
    )
  })

  it('submits command previews without making them executable', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response({ executable: false }))
    vi.stubGlobal('fetch', fetchMock)

    await previewCommand('live', 'approve candidate-1')

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/commands/preview'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ environment: 'live', text: 'approve candidate-1', target_id: undefined }),
      }),
    )
  })

  it('submits versioned approval mutations with the selected environment', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response({ recommendation: { status: 'approved' } }))
    vi.stubGlobal('fetch', fetchMock)

    await approveRecovery('recommendation-1', {
      environment: 'test',
      expected_version: 2,
      idempotency_key: 'approval-test-1',
      reason: 'Approve the eligible simulated recovery.',
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/recovery/recommendation-1/approve'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          environment: 'test',
          expected_version: 2,
          idempotency_key: 'approval-test-1',
          reason: 'Approve the eligible simulated recovery.',
        }),
      }),
    )
  })

  it('keeps scenario reset explicitly scoped to Test', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response({ environment: 'test', snapshot_id: 'test-snapshot', audit_retained: true }))
    vi.stubGlobal('fetch', fetchMock)

    await resetScenario()

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/scenarios/reset'),
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ environment: 'test' }) }),
    )
  })
})
