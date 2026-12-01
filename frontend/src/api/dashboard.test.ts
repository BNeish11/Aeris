import { describe, expect, it, vi } from 'vitest'
import { getOverview, previewCommand } from './dashboard'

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
})
