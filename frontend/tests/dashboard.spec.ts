import { expect, test, type Page } from '@playwright/test'

const meta = {
  environment: 'test',
  snapshot_id: 'snapshot-browser-test',
  updated_at: '2026-12-01T12:00:00Z',
  stale: false,
  provenance: 'browser-validation',
}

async function installApiFixtures(page: Page, failOverview = false) {
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const path = url.pathname
    if (path.endsWith('/system/events')) {
      await route.fulfill({
        status: 200,
        contentType: 'text/event-stream',
        body: 'event: heartbeat\ndata: {"environment":"test"}\n\n',
      })
      return
    }
    if (path.endsWith('/auth/login')) {
      await route.fulfill({ json: { authenticated: true, actor: 'coo', role: 'COO' } })
      return
    }
    if (path.endsWith('/auth/session')) {
      await route.fulfill({ json: { authenticated: true, actor: 'coo', role: 'COO' } })
      return
    }
    if (path.endsWith('/auth/logout')) {
      await route.fulfill({ json: { authenticated: false } })
      return
    }
    if (path.endsWith('/overview')) {
      if (failOverview) {
        await route.fulfill({ status: 503, body: 'operational_data_unavailable' })
        return
      }
      await route.fulfill({ json: { meta, summary: { flights: 10, crew: 20, passenger_groups: 30 }, health: { overall_score: 88, status: 'Healthy', previous_score: 84, trend: 'improving' }, events: [], updates: [] } })
      return
    }
    if (path.includes('/operations/') || path.endsWith('/disruptions')) {
      await route.fulfill({ json: { meta, data: { items: [], total: 0, limit: 100, offset: 0 } } })
      return
    }
    if (path.endsWith('/recovery')) {
      await route.fulfill({ json: { meta, plans: [], recommendations: [], actions: { mutations_enabled: false, reason: 'No plans in browser fixture.' } } })
      return
    }
    if (path.endsWith('/progress')) {
      await route.fulfill({ json: { meta, tasks: [], operational_trend: [] } })
      return
    }
    if (path.endsWith('/analytics')) {
      await route.fulfill({ json: { meta, snapshots: [], health_scores: [] } })
      return
    }
    if (path.endsWith('/audit')) {
      await route.fulfill({ json: { meta, items: [] } })
      return
    }
    if (path.endsWith('/agents')) {
      await route.fulfill({ json: { meta, workflows: [], agents: [], tools: [] } })
      return
    }
    if (path.endsWith('/settings')) {
      await route.fulfill({ json: { meta, rules: [], sources: [], editable: false } })
      return
    }
    if (path.endsWith('/commands/preview')) {
      await route.fulfill({ json: { interpretation: 'Preview only.', intent_type: 'consequential', requires_confirmation: true, executable: false } })
      return
    }
    if (path.endsWith('/commands/confirm')) {
      await route.fulfill({ json: { confirmed: true } })
      return
    }
    if (path.endsWith('/environment')) {
      await route.fulfill({ json: { environment: 'live', scenario_id: null } })
      return
    }
    if (path.endsWith('/scenarios/reset')) {
      await route.fulfill({ json: { environment: 'test', snapshot_id: 'snapshot-reset', audit_retained: true } })
      return
    }
    await route.fulfill({ json: { meta, confirmed: true } })
  })
}

test('navigates the nine tabs and preserves the command center', async ({ page }) => {
  await installApiFixtures(page)
  await page.goto('/sign-in')
  await page.getByRole('button', { name: 'Enter command center' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()

  for (const label of ['Operations', 'Disruptions', 'Recovery', 'Progress', 'Scenario Lab', 'Analytics', 'Activity & Audit', 'Settings']) {
    await page.getByRole('link', { name: label }).click()
    await expect(page.locator('h1', { hasText: label })).toBeVisible()
  }

  await page.getByRole('button', { name: 'Collapse sidebar' }).click()
  await expect(page.getByRole('button', { name: 'Expand sidebar' })).toBeVisible()
  await page.getByRole('button', { name: 'Command center' }).click()
  await page.getByPlaceholder('Ask for an operational assessment').fill('approve recommendation-1')
  await page.getByRole('button', { name: 'Preview intent' }).click()
  await expect(page.getByText('Backend confirmation required')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Confirm backend action' })).toBeDisabled()
  await page.getByPlaceholder('Recommendation ID').fill('recommendation-1')
  await expect(page.getByRole('button', { name: 'Confirm backend action' })).toBeEnabled()
  await page.screenshot({ path: 'test-results/dashboard-1440.png', fullPage: true })
})

test('shows explicit empty and error states', async ({ page }) => {
  await installApiFixtures(page, true)
  await page.goto('/sign-in')
  await page.getByRole('button', { name: 'Enter command center' }).click()
  await expect(page.getByRole('alert')).toContainText('Unable to load persisted data.', { timeout: 15_000 })
  await page.goto('/operations')
  await expect(page.getByText('No flights records in test mode.')).toBeVisible()
})