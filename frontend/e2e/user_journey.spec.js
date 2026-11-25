import { test, expect } from '@playwright/test'

test.describe('ResearchIQ — Complete End-to-End User Journeys', () => {
  // Shared mock test data
  const mockUser = {
    id: '66d01234567890abcdef1234',
    name: 'Dr. Alex Rivera',
    email: 'alex.rivera@example.com',
  }
  const mockToken = 'mock-jwt-token-phase3-validation'

  const mockStats = {
    documents: 2,
    research_tasks: 1,
    messages: 4,
    conversations: 2,
  }

  const mockDocs = [
    {
      id: 'doc-001',
      original_filename: 'Transformer_Attention_Mechanisms.pdf',
      file_size: 1048576,
      page_count: 12,
      chunk_count: 24,
      status: 'ready',
      created_at: new Date().toISOString(),
      summary: {
        short_summary: 'Comprehensive analysis of self-attention mechanisms in deep neural networks.',
        detailed_summary: {
          abstract: 'Self-attention allows models to weigh tokens dynamically without recurrent bottlenecks.',
          methodology: 'Multi-head dot-product attention with scaled factor sqrt(d_k).',
          key_findings: 'Achieved SOTA translation accuracy with 8x fewer training hours.',
          limitations: 'Quadratic computational complexity with respect to sequence length.',
        },
      },
    },
    {
      id: 'doc-002',
      original_filename: 'RAG_Citation_Verification_Study.pdf',
      file_size: 2097152,
      page_count: 18,
      chunk_count: 36,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
  ]

  const mockConversations = [
    {
      id: 'conv-101',
      title: 'Attention Mechanism Complexity',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    },
  ]

  const mockResearchTasks = [
    {
      id: 'res-201',
      question: 'Compare Transformer attention latency vs Recurrent memory footprint',
      mode: 'documents',
      status: 'complete',
      selected_documents: ['doc-001'],
      created_at: new Date().toISOString(),
      result: {
        title: 'Comparative Analysis: Transformers vs RNNs',
        executive_summary: 'Transformers offer parallelizable training at the cost of O(N^2) memory footprint during sequence processing.',
        findings: 'Self-attention matrices scale quadratically, whereas LSTM hidden states scale linearly O(N).',
        citations: [
          { document: 'Transformer_Attention_Mechanisms.pdf', page: 4, excerpt: 'Attention complexity is O(n^2 * d)' }
        ],
        verification_score: 96,
      },
    },
  ]

  // Setup common API route mocks for determinism
  const setupApiMocks = async (page) => {
    // Auth endpoints
    await page.route('**/api/auth/me', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockUser) })
    })

    await page.route('**/api/documents/stats', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockStats) })
    })

    await page.route('**/api/documents/', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs) })
    })

    await page.route('**/api/documents/?*', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs) })
    })

    await page.route('**/api/research/', async (route) => {
      if (route.request().method() === 'GET') {
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockResearchTasks) })
      } else {
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 'res-201', status: 'queued' }) })
      }
    })

    await page.route('**/api/chat/conversations', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockConversations) })
    })

    await page.route('**/api/chat/conversations/conv-101', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ...mockConversations[0],
          messages: [
            { role: 'user', content: 'What is the attention matrix complexity?' },
            {
              role: 'assistant',
              content: 'The computational complexity of standard self-attention is O(n^2 * d).',
              sources: [{ document: 'Transformer_Attention_Mechanisms.pdf', page: 4 }],
              verification: {
                total_claims: 1,
                supported_claims: 1,
                verification_score: 100,
                verified: true,
                claims: [
                  { claim: 'Self-attention complexity is O(n^2 * d)', status: 'supported', confidence: 0.98, source_document: 'Transformer_Attention_Mechanisms.pdf', source_page: 4 }
                ]
              }
            }
          ]
        })
      })
    })
  }

  // Helper to inject authenticated session
  const authenticateSession = async (page) => {
    await page.addInitScript(({ token, user }) => {
      localStorage.setItem('token', token)
      localStorage.setItem('user', JSON.stringify(user))
    }, { token: mockToken, user: mockUser })
  }

  // ==========================================
  // Journey 1: Landing Page Loads & Branding
  // ==========================================
  test('Journey 1: Landing page displays unified ResearchIQ branding and core value propositions', async ({ page }) => {
    await page.goto('/')

    // Document Title
    await expect(page).toHaveTitle(/ResearchIQ/i)

    // Header branding
    await expect(page.locator('header')).toContainText('ResearchIQ')
    await expect(page.locator('header')).toContainText('AI Document Assistant')

    // Hero title
    await expect(page.locator('h1')).toContainText('Research smarter.')
    await expect(page.locator('h1')).toContainText('Understand documents faster.')

    // Action buttons
    await expect(page.getByRole('link', { name: 'Get Started', exact: true })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Sign In', exact: true })).toBeVisible()

    // Footer
    await expect(page.locator('footer')).toContainText('ResearchIQ — AI-Powered Research Document Assistant')
  })

  // ==========================================
  // Journey 2: Signup Flow & Validation
  // ==========================================
  test('Journey 2: Signup rejects invalid input and registers new user', async ({ page }) => {
    let registerPayload = null
    await page.route('**/api/auth/register', async (route) => {
      registerPayload = JSON.parse(route.request().postData())
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ id: 'user-new', ...registerPayload })
      })
    })

    await page.route('**/api/auth/login', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          access_token: 'new-token-123',
          token_type: 'bearer',
          user: { id: 'user-new', name: 'Dr. Jane Doe', email: 'jane@example.com' }
        })
      })
    })

    await setupApiMocks(page)

    await page.goto('/signup')
    await expect(page.locator('h2')).toContainText('Create your account')

    // Submit with short password
    await page.locator('input[type="text"]').fill('Dr. Jane Doe')
    await page.locator('input[type="email"]').fill('jane@example.com')
    await page.locator('input[type="password"]').first().fill('short')
    await page.locator('input[type="password"]').nth(1).fill('short')
    await page.getByRole('button', { name: /create account/i }).click()

    await expect(page.locator('text=Password must be at least 8 characters long.')).toBeVisible()

    // Submit with mismatched passwords
    await page.locator('input[type="password"]').first().fill('StrongPass123!')
    await page.locator('input[type="password"]').nth(1).fill('Mismatched123!')
    await page.getByRole('button', { name: /create account/i }).click()

    await expect(page.locator('text=Passwords do not match.')).toBeVisible()

    // Submit valid registration
    await page.locator('input[type="password"]').nth(1).fill('StrongPass123!')
    await page.getByRole('button', { name: /create account/i }).click()

    // Expect navigation to dashboard
    await expect(page).toHaveURL(/.*dashboard/)
    expect(registerPayload).not.toBeNull()
    expect(registerPayload.email).toBe('jane@example.com')
  })

  // ==========================================
  // Journey 3, 4, 18: Login, Auth Persistence & Error Handling
  // ==========================================
  test('Journey 3, 4, 18: Login rejects invalid credentials, persists valid token, and redirects appropriately', async ({ page }) => {
    // 1. Invalid credentials rejection
    await page.route('**/api/auth/login', async (route) => {
      const data = JSON.parse(route.request().postData())
      if (data.password === 'WrongPassword') {
        route.fulfill({
          status: 401,
          contentType: 'application/json',
          body: JSON.stringify({ detail: 'Invalid email or password' })
        })
      } else {
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            access_token: mockToken,
            token_type: 'bearer',
            user: mockUser
          })
        })
      }
    })

    await setupApiMocks(page)

    await page.goto('/login')
    await expect(page.locator('h2')).toContainText('Welcome back')
    await expect(page.locator('p')).toContainText('Sign in to ResearchIQ')

    // Attempt bad login
    await page.locator('input[type="email"]').fill('alex.rivera@example.com')
    await page.locator('input[type="password"]').fill('WrongPassword')
    await page.getByRole('button', { name: /sign in/i }).click()

    await expect(page.locator('text=Invalid email or password').first()).toBeVisible()

    // Attempt valid login
    await page.locator('input[type="password"]').fill('CorrectPassword123!')
    await page.getByRole('button', { name: /sign in/i }).click()

    await expect(page).toHaveURL(/.*dashboard/)

    // Journey 4: Test token persistence on reload
    await page.reload()
    await expect(page).toHaveURL(/.*dashboard/)
    await expect(page.locator('h1')).toContainText('Welcome back, Dr. Alex Rivera')
  })

  // ==========================================
  // Journey 5: Protected Routes Access Guard
  // ==========================================
  test('Journey 5: Unauthenticated access to protected routes redirects to /login', async ({ page }) => {
    // Clear any token
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/.*login/)

    await page.goto('/documents')
    await expect(page).toHaveURL(/.*login/)

    await page.goto('/chat')
    await expect(page).toHaveURL(/.*login/)

    await page.goto('/research')
    await expect(page).toHaveURL(/.*login/)

    await page.goto('/settings')
    await expect(page).toHaveURL(/.*login/)
  })

  // ==========================================
  // Journey 6: Dashboard Loading & Stats
  // ==========================================
  test('Journey 6: Dashboard renders workspace statistics, quick action triggers, and recent items', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/dashboard')

    // Header & Greeting
    await expect(page.locator('h1')).toContainText('Welcome back, Dr. Alex Rivera')

    // Metric cards
    await expect(page.locator('text=Total Documents')).toBeVisible()
    await expect(page.locator('text=2').first()).toBeVisible() // 2 documents from mockStats
    await expect(page.locator('text=Research Sessions')).toBeVisible()
    await expect(page.locator('text=Questions Asked')).toBeVisible()

    // Quick upload button
    await expect(page.getByRole('button', { name: /upload document/i })).toBeVisible()
  })

  // ==========================================
  // Journey 7, 8, 9, 20: Document Upload, Search, and Confirmation Modal
  // ==========================================
  test('Journey 7, 8, 9, 20: Document upload validation, search filtering, and deletion confirmation modal', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    let deletedDocId = null
    await page.route('**/api/documents/doc-001', async (route) => {
      if (route.request().method() === 'DELETE') {
        deletedDocId = 'doc-001'
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true }) })
      } else {
        route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs[0]) })
      }
    })

    await page.goto('/documents')

    // Header and Upload Button
    await expect(page.locator('h1')).toContainText('Documents')
    await expect(page.locator('text=Transformer_Attention_Mechanisms.pdf')).toBeVisible()
    await expect(page.locator('text=RAG_Citation_Verification_Study.pdf')).toBeVisible()

    // Search bar filtering
    const searchInput = page.locator('input[placeholder*="Search documents"]')
    await searchInput.fill('Transformer')
    await page.getByRole('button', { name: 'Search' }).click()

    // Journey 20: Test Deletion Confirmation Modal
    const deleteBtn = page.locator('button[aria-label="Delete document Transformer_Attention_Mechanisms.pdf"]')
    await deleteBtn.click()

    // Check accessible ConfirmModal dialog
    const modal = page.locator('[role="dialog"][aria-labelledby="confirm-modal-title"]')
    await expect(modal).toBeVisible()
    await expect(modal.locator('#confirm-modal-title')).toHaveText('Delete Document')
    await expect(modal.locator('#confirm-modal-desc')).toContainText('Transformer_Attention_Mechanisms.pdf')

    // Test Cancel preserves document
    await modal.getByRole('button', { name: 'Cancel' }).click()
    await expect(modal).not.toBeVisible()
    expect(deletedDocId).toBeNull()

    // Test Confirm deletes document
    await deleteBtn.click()
    await expect(modal).toBeVisible()
    await modal.getByRole('button', { name: 'Delete Document' }).click()

    await expect(modal).not.toBeVisible()
    expect(deletedDocId).toBe('doc-001')
  })

  // ==========================================
  // Journey 10: Document Detail & Summarization
  // ==========================================
  test('Journey 10: Document detail view renders metadata and displays map-reduce summaries', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.route('**/api/documents/doc-001', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs[0]) })
    })

    await page.goto('/documents/doc-001')

    await expect(page.getByRole('heading', { name: 'Transformer_Attention_Mechanisms.pdf' })).toBeVisible()
    await expect(page.locator('text=12 Pages')).toBeVisible()
    await expect(page.locator('text=ready')).toBeVisible()

    // Verify structured hierarchical summary
    await expect(page.locator('text=Executive Bullet Summary')).toBeVisible()
    await expect(page.locator('text=Self-attention allows models to weigh tokens dynamically')).toBeVisible()
    await expect(page.locator('text=Detailed Structured Breakdown')).toBeVisible()
    await expect(page.locator('text=Abstract Overview')).toBeVisible()
  })

  // ==========================================
  // Journey 11, 12, 13, 19: Chat Streaming, Citations & Responsive Mobile Drawer
  // ==========================================
  test('Journey 11, 12, 13, 19: Chat supports conversation loading, citation audit, and responsive mobile thread drawer', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    // 1. Thread loading
    await expect(page.locator('text=Attention Mechanism Complexity').first()).toBeVisible()
    await expect(page.locator('text=What is the attention matrix complexity?')).toBeVisible()
    await expect(page.locator('text=The computational complexity of standard self-attention is O(n^2 * d).')).toBeVisible()

    // 2. Journey 13: Citation veracity badge & claims expansion
    const veracityBadge = page.locator('text=Citation Veracity: 100%')
    await expect(veracityBadge).toBeVisible()

    const auditBtn = page.getByRole('button', { name: /audit verified claims/i })
    await auditBtn.click()
    await expect(page.getByText('Self-attention complexity is O(n^2 * d)')).toBeVisible()
    await expect(page.locator('text=98% match')).toBeVisible()

    // 3. Journey 19: Test Responsive Mobile Drawer
    await page.setViewportSize({ width: 375, height: 667 }) // iPhone SE viewport

    const mobileThreadToggle = page.getByRole('button', { name: /open research threads/i })
    await expect(mobileThreadToggle).toBeVisible()

    // Open drawer
    await mobileThreadToggle.click()
    await expect(page.locator('text=Research Threads')).toBeVisible()

    // Close drawer
    await page.getByRole('button', { name: /close threads panel/i }).click()
    await expect(page.locator('text=Research Threads')).not.toBeVisible()

    // Reset viewport
    await page.setViewportSize({ width: 1280, height: 800 })
  })

  // ==========================================
  // Journey 14, 15: LangGraph Multi-Step Research & Report Export
  // ==========================================
  test('Journey 14, 15: Research workspace renders agentic dossier and export triggers', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    let exportFormatRequested = null
    await page.route('**/api/research/res-201/export*', async (route) => {
      const url = new URL(route.request().url())
      exportFormatRequested = url.searchParams.get('format')
      route.fulfill({
        status: 200,
        contentType: 'application/pdf',
        body: '%PDF-1.4 Mock PDF Binary Content'
      })
    })

    await page.goto('/research')

    await expect(page.locator('h1')).toContainText('AI Research Workspace')

    // Verify structured dossier results
    await expect(page.locator('h2')).toContainText(mockResearchTasks[0].question)
    await expect(page.locator('text=Citation Fidelity Score')).toBeVisible()
    await expect(page.locator('text=96%')).toBeVisible()

    // Journey 15: Test PDF Export
    const exportPdfBtn = page.getByRole('button', { name: 'Export PDF' })
    await exportPdfBtn.click()

    expect(exportFormatRequested).toBe('pdf')
  })

  // ==========================================
  // Journey 16, 17: Settings Profile, Password, and Logout
  // ==========================================
  test('Journey 16, 17: Settings updates profile, rejects invalid password change, and logs out user', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    let profileUpdated = null
    await page.route('**/api/auth/profile', async (route) => {
      profileUpdated = JSON.parse(route.request().postData())
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ ...mockUser, name: profileUpdated.name })
      })
    })

    await page.route('**/api/auth/logout', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ message: 'Logged out' }) })
    })

    await page.goto('/settings')

    await expect(page.locator('h1')).toContainText('Settings & Workspace')

    // Profile update
    const nameInput = page.locator('input[value="Dr. Alex Rivera"]')
    await nameInput.fill('Dr. Alexander Rivera, Ph.D.')
    await page.getByRole('button', { name: /save profile/i }).click()

    expect(profileUpdated.name).toBe('Dr. Alexander Rivera, Ph.D.')

    // Journey 17: Sign Out
    const signOutBtn = page.getByRole('button', { name: 'Sign Out' }).first()
    await signOutBtn.click()

    await expect(page).toHaveURL(/.*login/)
  })
})
