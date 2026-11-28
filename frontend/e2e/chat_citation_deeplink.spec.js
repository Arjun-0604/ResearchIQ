import { test, expect } from '@playwright/test'

test.describe('ResearchIQ — Phase 3 Chat Citation Deep-Linking', () => {
  const mockUser = {
    id: '66d01234567890abcdef1234',
    name: 'Dr. Alex Rivera',
    email: 'alex.rivera@example.com',
  }
  const mockToken = 'mock-jwt-token-phase3-validation'

  const mockDocs = [
    {
      id: 'doc-001',
      original_filename: 'Transformer_Attention_Mechanisms.pdf',
      file_size: 1048576,
      page_count: 3,
      chunk_count: 6,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
    {
      id: 'doc-002',
      original_filename: 'Transformer_Attention_Part2.pdf',
      file_size: 1048576,
      page_count: 3,
      chunk_count: 6,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
  ]

  const mockConversations = [
    {
      id: 'conv-001',
      title: 'Attention Mechanism Research',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    },
  ]

  const mockConversationData = {
    id: 'conv-001',
    title: 'Attention Mechanism Research',
    messages: [
      {
        id: 'msg-001',
        role: 'user',
        content: 'What is the computational complexity of self-attention mechanisms?',
        created_at: new Date().toISOString(),
      },
      {
        id: 'msg-002',
        role: 'assistant',
        content: 'Self-attention computational complexity is quadratic [Doc: Transformer_Attention_Mechanisms.pdf, Page: 3]. Note that [Transformer — Page 3] is ambiguous across multiple papers and [Unrelated_Book.pdf — Page 7] is unindexed.',
        sources: [
          {
            document: 'Transformer_Attention_Mechanisms.pdf',
            document_id: 'doc-001',
            page: 3,
            chunk_id: 2,
            passage_text: 'Self-attention computational complexity is O(N^2 * D) where N is sequence length.',
            relevance_score: 0.95,
          },
          {
            document: 'Transformer_Attention_Part2.pdf',
            document_id: 'doc-002',
            page: 3,
            chunk_id: 1,
            passage_text: 'Secondary transformer model results.',
            relevance_score: 0.80,
          },
          {
            document: 'Missing_ID_Document.pdf',
            document_id: null,
            page: 1,
            chunk_id: 0,
            passage_text: 'Legacy document without backend identifier.',
            relevance_score: 0.50,
          },
        ],
        verification: {
          verified: true,
          verification_score: 95,
          total_claims: 1,
          supported_claims: 1,
          partially_supported_claims: 0,
          unsupported_claims: 0,
          claims: [
            {
              claim: 'Self-attention computational complexity is quadratic.',
              status: 'supported',
              confidence: 0.95,
              document_id: 'doc-001',
              source_document: 'Transformer_Attention_Mechanisms.pdf',
              source_page: 3,
              source_excerpt: 'Self-attention computational complexity is O(N^2 * D).',
              passage_text: 'Self-attention computational complexity is O(N^2 * D) where N is sequence length.',
              anchor_phrase: 'Self-attention computational complexity is O(N^2 * D)',
            },
          ],
        },
        created_at: new Date().toISOString(),
      },
    ],
  }

  // 3-page synthetic PDF containing extractable text matching the cited passage
  const mockPdfBase64 =
    'JVBERi0xLjMKJZOMi54gUmVwb3J0TGFiIEdlbmVyYXRlZCBQREYgZG9jdW1lbnQgKG9wZW5zb3VyY2UpCjEgMCBvYmoKPDwKL0YxIDIgMCBSCj4+CmVuZG9iagoyIDAgb2JqCjw8Ci9CYXNlRm9udCAvSGVsdmV0aWNhIC9FbmNvZGluZyAvV2luQW5zaUVuY29kaW5nIC9OYW1lIC9GMSAvU3VidHlwZSAvVHlwZTEgL1R5cGUgL0ZvbnQKPj4KZW5kb2JqCjMgMCBvYmoKPDwKL0NvbnRlbnRzIDkgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNCAwIG9iago8PAovQ29udGVudHMgMTAgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNSAwIG9iago8PAovQ29udGVudHMgMTEgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNiAwIG9iago8PAovUGFnZU1vZGUgL1VzZU5vbmUgL1BhZ2VzIDggMCBSIC9UeXBlIC9DYXRhbG9nCj4+CmVuZG9iago3IDAgb2JqCjw8Ci9BdXRob3IgKGFub255bW91cykgL0NyZWF0aW9uRGF0ZSAoRDoyMDI2MTEwNzIyMzczOCswNScwMCcpIC9DcmVhdG9yIChhbm9ueW1vdXMpIC9LZXl3b3JkcyAoKSAvTW9kRGF0ZSAoRDoyMDI2MTEwNzIyMzczOCswNScwMCcpIC9Qcm9kdWNlciAoUmVwb3J0TGFiIFBERiBMaWJyYXJ5IC0gXChvcGVuc291cmNlXCkpIAogIC9TdWJqZWN0ICh1bnNwZWNpZmllZCkgL1RpdGxlICh1bnRpdGxlZCkgL1RyYXBwZWQgL0ZhbHNlCj4+CmVuZG9iago4IDAgb2JqCjw8Ci9Db3VudCAzIC9LaWRzIFsgMyAwIFIgNCAwIFIgNSAwIFIgXSAvVHlwZSAvUGFnZXMKPj4KZW5kb2JqCjkgMCBvYmoKPDwKL0ZpbHRlciBbIC9BU0NJSTg1RGVjb2RlIC9GbGF0ZURlY29kZSBdIC9MZW5ndGggMTM2Cj4+CnN0cmVhbQpHYXBRaDBFPUYsMFVcSDNUXHBOWVReUUtrP3RjPklQLDtXI1UxXjIzaWhQRU1fP0NXNEtJU2k5ME1qR14yLEZTIzxSOyJCOU1cWUJacjZEOy5rL1Y6Ljg7RzpiZzAzOWFdQWBzOSRBZVxiOmgiNC9Mbz1OI2cjc01kL29gMV5dYV8tWlEqWn4+ZW5kc3RyZWFtCmVuZG9iagoxMCAwIG9iago8PAovRmlsdGVyIFsgL0FTQ0lJODVEZWNvZGUgL0ZsYXRlRGVjb2RlIF0gL0xlbmd0aCAxMzAKPj4Kc3RyZWFtCkdhcFFoMEU9RiwwVVxIM1RccE5ZVF5RS2s/dGM+SVAsO1cjVTFeMjNpaFBFTV8/Q1c0S0lTaTkwTWpHXjIsRlMjPFI7IkI5TVxZQlo7UFg2OVs2QmRhdE0iNDsrTGlMSj4xOWMsKSxPYVUyM1BYTz1aKHMvV15QTz5RP0RyKU0lfj5lbmRzdHJlYW0KZW5kb2JqCjExIDAgb2JqCjw8Ci9GaWx0ZXIgWyAvQVNDSUk4NURlY29kZSAvRmxhdGVEZWNvZGUgXSAvTGVuZ3RoIDIyNwo+PgpzdHJlYW0KR2FyVzJibU08QSY7OUw5YD5obFNQRzM6PG9kJzM8TlpzLmRbPzM7UnEqRm9PVkgkR1woNypjYkdKPCREV0hkPCMiZnFpPT43UjVqJ11BVEkqK0ZcXyhhUFplOkg7b2UvZjchMWlJT1pXT1dmZXFdIWJGWEZjL1AvWlNfVm1rYjE/T21CSmtjbzJDQXVmI0pCaixybjxLbCg0Pjc8WTVibjkuNlxfTGIkRj0rI0o9MVwnXXAlJiIrUUI6RFMpKC1IYFlmQC5mYCIucXVCKDVbL1ZGKVZMO0ZoXXJXJT1LYkw4fj5lbmRzdHJlYW0KZW5kb2JqCnhyZWYKMCAxMgowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDAwMDAwNjEgMDAwMDAgbiAKMDAwMDAwMDA5MiAwMDAwMCBuIAowMDAwMDAwMTk5IDAwMDAwIG4gCjAwMDAwMDA0MDIgMDAwMDAgbiAKMDAwMDAwMDYwNiAwMDAwMCBuIAowMDAwMDAwODEwIDAwMDAwIG4gCjAwMDAwMDA4NzggMDAwMDAgbiAKMDAwMDAwMTEzOSAwMDAwMCBuIAowMDAwMDAxMjEwIDAwMDAwIG4gCjAwMDAwMDE0MzYgMDAwMDAgbiAKMDAwMDAwMTY1NyAwMDAwMCBuIAp0cmFpbGVyCjw8Ci9JRCAKWzw3YzY4ZmU3MTAwZmJhN2Y5OWNiZmI3YTMxODczMDIxMT48N2M2OGZlNzEwMGZiYTdmOTljYmZiN2EzMTg3MzAyMTE+XQolIFJlcG9ydExhYiBnZW5lcmF0ZWQgUERGIGRvY3VtZW50IC0tIGRpZ2VzdCAob3BlbnNvdXJjZSkKCi9JbmZvIDcgMCBSCi9Sb290IDYgMCBSCi9TaXplIDEyCj4+CnN0YXJ0eHJlZgoxOTc1CiUlRU9GCg=='

  const authenticateSession = async (page) => {
    await page.addInitScript(
      ({ user, token }) => {
        window.localStorage.setItem('token', token)
        window.localStorage.setItem('user', JSON.stringify(user))
      },
      { user: mockUser, token: mockToken }
    )
  }

  const setupApiMocks = async (page) => {
    await page.route('**/api/auth/me', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockUser) })
    })

    await page.route('**/api/documents/stats', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ documents: 2, research_tasks: 0, messages: 2, conversations: 1 }) })
    })

    await page.route('**/api/documents/', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs) })
    })

    await page.route('**/api/chat/conversations', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockConversations) })
    })

    await page.route('**/api/chat/conversations/conv-001', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockConversationData) })
    })

    await page.route('**/api/documents/doc-001/file', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/pdf',
        body: Buffer.from(mockPdfBase64, 'base64'),
      })
    })
  }

  test('Test 1 — Source card with valid document_id opens PDF viewer modal at correct page', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    // Find and click the interactive source card
    const sourceCard = page.getByRole('button', { name: /Open Transformer_Attention_Mechanisms\.pdf \(Page 3\)/i })
    await expect(sourceCard).toBeVisible()
    await sourceCard.click()

    // Verify PDF viewer modal opens
    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()
    await expect(modal).toHaveAttribute('aria-modal', 'true')
    await expect(page.locator('#pdf-viewer-title')).toContainText('Transformer_Attention_Mechanisms.pdf')
    await expect(page.locator('text=Page 3 of 3')).toBeVisible()

    // Verify Evidence Provenance panel
    await expect(page.locator('text=Evidence Provenance')).toBeVisible()
    await expect(page.locator('text=Cited Source Passage')).toBeVisible()
  })

  test('Test 2 — Verified claim "Open in PDF" action opens viewer with claim provenance preserved', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    // Expand verified claims drawer
    const auditBtn = page.getByRole('button', { name: /Audit verified claims details|Audit claims/i })
    await expect(auditBtn).toBeVisible()
    await auditBtn.click()

    // Click "Open in PDF" for the verified claim
    const openInPdfBtn = page.getByRole('button', { name: 'Open in PDF' })
    await expect(openInPdfBtn).toBeVisible()
    await openInPdfBtn.click()

    // Verify modal opens with claim details
    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()
    await expect(modal.locator('#pdf-viewer-title')).toContainText('Transformer_Attention_Mechanisms.pdf')
    await expect(modal.locator('text=Verified Research Claim')).toBeVisible()
    await expect(modal.getByText('Self-attention computational complexity is quadratic.', { exact: true })).toBeVisible()
  })

  test('Test 3 — Source card with missing document_id is disabled and prevents navigation', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    // Missing ID source card should be disabled
    const disabledCard = page.getByRole('button', { name: /Missing_ID_Document\.pdf/i })
    await expect(disabledCard).toBeVisible()
    await expect(disabledCard).toBeDisabled()

    // Click should not open modal
    await disabledCard.click({ force: true })
    const modal = page.locator('div[role="dialog"]')
    await expect(modal).not.toBeVisible()
  })

  test('Test 4 — Ambiguous or unindexed inline citations do not open viewer; unambiguous ones do', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    // Ambiguous and unindexed citations remain plain text without interactive button
    await expect(page.getByText('[Transformer — Page 3]')).toBeVisible()
    await expect(page.getByText('[Unrelated_Book.pdf — Page 7]')).toBeVisible()
    await expect(page.getByRole('button', { name: /Transformer — Page 3/i })).not.toBeVisible()
    await expect(page.getByRole('button', { name: /Unrelated_Book/i })).not.toBeVisible()

    // Unambiguous citation is interactive
    const unambiguousBtn = page.getByRole('button', { name: /\[Doc: Transformer_Attention_Mechanisms\.pdf, Page: 3\]/i })
    await expect(unambiguousBtn).toBeVisible()
    await unambiguousBtn.click()

    // Opens viewer at page 3
    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()
    await expect(page.locator('#pdf-viewer-title')).toContainText('Transformer_Attention_Mechanisms.pdf')
    await expect(page.locator('text=Page 3 of 3')).toBeVisible()
  })

  test('Test 5 — Closing the viewer preserves chat thread, messages, and state', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    // Open viewer from source card
    const sourceCard = page.getByRole('button', { name: /Open Transformer_Attention_Mechanisms\.pdf \(Page 3\)/i })
    await sourceCard.click()

    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()

    // Close via Close button
    const closeBtn = page.getByTitle(/Close Viewer/i)
    await closeBtn.click()
    await expect(modal).not.toBeVisible()

    // Verify conversation messages and thread title remain intact
    await expect(page.locator('text=Self-attention computational complexity is quadratic')).toBeVisible()
    await expect(page.locator('text=Attention Mechanism Research').first()).toBeVisible()
  })

  test('Test 6 — Text passage highlighting renders visual highlight overlay on canvas', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/chat')

    const sourceCard = page.getByRole('button', { name: /Open Transformer_Attention_Mechanisms\.pdf \(Page 3\)/i })
    await sourceCard.click()

    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()

    // Verify canvas and visual highlight overlay
    await expect(page.locator('canvas')).toBeVisible({ timeout: 10000 })
    await expect(page.locator('text=Passage Highlighted')).toBeVisible({ timeout: 10000 })
    await expect(page.locator('.bg-yellow-300\\/40').first()).toBeVisible()
  })
})
