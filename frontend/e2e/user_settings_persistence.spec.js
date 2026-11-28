import { test, expect } from '@playwright/test'

test.describe('ResearchIQ — Phase 4 User Settings Persistence', () => {
  const mockUser = {
    id: '66d01234567890abcdef1234',
    name: 'Dr. Alex Rivera',
    email: 'alex.rivera@example.com',
  }
  const mockToken = 'mock-jwt-token-phase4-settings'

  const mockInitialSettings = {
    user_id: '66d01234567890abcdef1234',
    default_model: 'openai/gpt-4o-mini',
    default_temperature: 0.2,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  }

  const authenticateSession = async (page) => {
    await page.addInitScript(
      ({ user, token }) => {
        window.localStorage.setItem('token', token)
        window.localStorage.setItem('user', JSON.stringify(user))
      },
      { user: mockUser, token: mockToken }
    )
  }

  test.beforeEach(async ({ page }) => {
    await authenticateSession(page)

    await page.route('**/api/auth/me', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockUser) })
    })

    await page.route('**/api/documents/stats', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ documents: 0, research_tasks: 0, messages: 0, conversations: 0 }) })
    })
  })

  test('Test 1: Default settings load and render correctly for authenticated user', async ({ page }) => {
    await page.route('**/api/auth/settings', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockInitialSettings) })
    })

    await page.goto('/settings')
    await page.waitForLoadState('networkidle')

    // Verify AI Model Settings card
    await expect(page.getByRole('heading', { name: 'AI Model Settings' })).toBeVisible()

    // Verify select value
    const modelSelect = page.locator('select')
    await expect(modelSelect).toHaveValue('openai/gpt-4o-mini')

    // Verify range input value and label
    const tempInput = page.locator('input[type="range"]')
    await expect(tempInput).toHaveValue('0.2')
    await expect(page.getByText('Temperature (0.2)')).toBeVisible()

    // Verify Save Model Settings button exists
    await expect(page.getByRole('button', { name: 'Save Model Settings' })).toBeVisible()
  })

  test('Test 2: Save updated model settings persists via PUT and shows success toast', async ({ page }) => {
    let currentSettings = { ...mockInitialSettings }

    await page.route('**/api/auth/settings', async (route) => {
      if (route.request().method() === 'GET') {
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(currentSettings) })
      } else if (route.request().method() === 'PUT') {
        const payload = route.request().postDataJSON()
        currentSettings = { ...currentSettings, ...payload }
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(currentSettings) })
      }
    })

    await page.goto('/settings')
    await page.waitForLoadState('networkidle')

    // Change model to Claude 3.5 Haiku
    const modelSelect = page.locator('select')
    await modelSelect.selectOption('anthropic/claude-3.5-haiku')
    await expect(modelSelect).toHaveValue('anthropic/claude-3.5-haiku')

    // Change temperature to 0.7
    const tempInput = page.locator('input[type="range"]')
    await tempInput.fill('0.7')
    await expect(page.getByText('Temperature (0.7)')).toBeVisible()

    // Click Save Model Settings
    await page.getByRole('button', { name: 'Save Model Settings' }).click()

    // Toast verification
    await expect(page.getByText('Model settings updated successfully!')).toBeVisible()
  })

  test('Test 3: Settings remain persistent across page reload', async ({ page }) => {
    const updatedSettings = {
      user_id: '66d01234567890abcdef1234',
      default_model: 'meta-llama/llama-3.3-70b-instruct',
      default_temperature: 0.6,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    }

    await page.route('**/api/auth/settings', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(updatedSettings) })
    })

    await page.goto('/settings')
    await page.waitForLoadState('networkidle')

    // Verify initial values reflect updated settings
    await expect(page.locator('select')).toHaveValue('meta-llama/llama-3.3-70b-instruct')
    await expect(page.locator('input[type="range"]')).toHaveValue('0.6')

    // Reload page
    await page.reload()
    await page.waitForLoadState('networkidle')

    // Verify values remain after reload
    await expect(page.locator('select')).toHaveValue('meta-llama/llama-3.3-70b-instruct')
    await expect(page.locator('input[type="range"]')).toHaveValue('0.6')
    await expect(page.getByText('Temperature (0.6)')).toBeVisible()
  })

  test('Test 4: Error toast displayed when PUT /api/auth/settings fails', async ({ page }) => {
    await page.route('**/api/auth/settings', async (route) => {
      if (route.request().method() === 'GET') {
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockInitialSettings) })
      } else if (route.request().method() === 'PUT') {
        route.fulfill({
          status: 422,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Invalid model selection' }),
        })
      }
    })

    await page.goto('/settings')
    await page.waitForLoadState('networkidle')

    // Click save
    await page.getByRole('button', { name: 'Save Model Settings' }).click()

    // Verify error toast
    await expect(page.getByText('Invalid model selection')).toBeVisible()
  })
})
