import { test, expect } from '@playwright/test'

test.describe('ResearchIQ — Phase 6 PDF Viewer & Visual Citation Provenance', () => {
  const mockUser = {
    id: '66d01234567890abcdef1234',
    name: 'Dr. Alex Rivera',
    email: 'alex.rivera@example.com',
  }
  const mockToken = 'mock-jwt-token-phase6-validation'

  const mockDocs = [
    {
      id: 'doc-001',
      original_filename: 'Transformer_Attention_Mechanisms.pdf',
      file_size: 1048576,
      page_count: 12,
      chunk_count: 24,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
  ]

  const mockResearchTasks = [
    {
      id: 'res-phase6',
      question: 'What is the computational complexity of self-attention mechanisms?',
      mode: 'documents',
      status: 'complete',
      selected_documents: ['doc-001'],
      created_at: new Date().toISOString(),
      result: {
        title: 'Transformer Attention Complexity Dossier',
        executive_summary: 'Self-attention provides quadratic computational scaling O(N^2 * D) with sequence length.',
        key_findings: [
          'Quadratic computational scaling requires linear attention approximations for long contexts.',
        ],
        detailed_analysis: 'Multi-head attention projects queries and keys into d_k dimensions.',
        verification_score: 95,
        verified: true,
        claims: [
          {
            claim: 'Self-attention computational complexity is quadratic O(N^2 * D) with sequence length.',
            status: 'supported',
            confidence: 0.95,
            document_id: 'doc-001',
            source_document: 'Transformer_Attention_Mechanisms.pdf',
            source_page: 3,
            source_excerpt: 'Self-attention computational complexity is O(N^2 * D).',
            passage_text: 'Self-attention computational complexity is O(N^2 * D) where N is sequence length.',
            anchor_phrase: 'Self-attention computational complexity is O(N^2 * D)',
          },
          {
            claim: 'Recurrent models maintain O(1) hidden state update memory footprint.',
            status: 'partially_supported',
            confidence: 0.65,
            document_id: 'doc-001',
            source_document: 'Transformer_Attention_Mechanisms.pdf',
            source_page: 5,
            source_excerpt: 'Recurrent models update sequential hidden states with fixed dimension.',
            passage_text: 'Recurrent hidden states process one token sequentially.',
            anchor_phrase: 'Recurrent models update sequential hidden states',
          },
        ],
        sources: [
          {
            source_name: 'Transformer_Attention_Mechanisms.pdf (p. 3)',
            document_id: 'doc-001',
            document: 'Transformer_Attention_Mechanisms.pdf',
            page: 3,
            type: 'document',
            passage_text: 'Self-attention computational complexity is O(N^2 * D).',
            relevance: 'Internal document match (score: 0.95)',
          },
        ],
      },
    },
  ]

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
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ documents: 1, research_tasks: 1, messages: 0, conversations: 0 }) })
    })

    await page.route('**/api/documents/', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs) })
    })

    await page.route('**/api/research/', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockResearchTasks) })
    })

    await page.route('**/api/research/res-phase6', async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockResearchTasks[0]) })
    })

    await page.route('**/api/documents/doc-001/file', async (route) => {
      // Valid multi-page PDF containing extractable text matching the cited claim
      const mockPdfBase64 =
        'JVBERi0xLjMKJZOMi54gUmVwb3J0TGFiIEdlbmVyYXRlZCBQREYgZG9jdW1lbnQgKG9wZW5zb3VyY2UpCjEgMCBvYmoKPDwKL0YxIDIgMCBSCj4+CmVuZG9iagoyIDAgb2JqCjw8Ci9CYXNlRm9udCAvSGVsdmV0aWNhIC9FbmNvZGluZyAvV2luQW5zaUVuY29kaW5nIC9OYW1lIC9GMSAvU3VidHlwZSAvVHlwZTEgL1R5cGUgL0ZvbnQKPj4KZW5kb2JqCjMgMCBvYmoKPDwKL0NvbnRlbnRzIDkgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNCAwIG9iago8PAovQ29udGVudHMgMTAgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNSAwIG9iago8PAovQ29udGVudHMgMTEgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNiAwIG9iago8PAovUGFnZU1vZGUgL1VzZU5vbmUgL1BhZ2VzIDggMCBSIC9UeXBlIC9DYXRhbG9nCj4+CmVuZG9iago3IDAgb2JqCjw8Ci9BdXRob3IgKGFub255bW91cykgL0NyZWF0aW9uRGF0ZSAoRDoyMDI2MTEwNzIyMzczOCswNScwMCcpIC9DcmVhdG9yIChhbm9ueW1vdXMpIC9LZXl3b3JkcyAoKSAvTW9kRGF0ZSAoRDoyMDI2MTEwNzIyMzczOCswNScwMCcpIC9Qcm9kdWNlciAoUmVwb3J0TGFiIFBERiBMaWJyYXJ5IC0gXChvcGVuc291cmNlXCkpIAogIC9TdWJqZWN0ICh1bnNwZWNpZmllZCkgL1RpdGxlICh1bnRpdGxlZCkgL1RyYXBwZWQgL0ZhbHNlCj4+CmVuZG9iago4IDAgb2JqCjw8Ci9Db3VudCAzIC9LaWRzIFsgMyAwIFIgNCAwIFIgNSAwIFIgXSAvVHlwZSAvUGFnZXMKPj4KZW5kb2JqCjkgMCBvYmoKPDwKL0ZpbHRlciBbIC9BU0NJSTg1RGVjb2RlIC9GbGF0ZURlY29kZSBdIC9MZW5ndGggMTM2Cj4+CnN0cmVhbQpHYXBRaDBFPUYsMFVcSDNUXHBOWVReUUtrP3RjPklQLDtXI1UxXjIzaWhQRU1fP0NXNEtJU2k5ME1qR14yLEZTIzxSOyJCOU1cWUJacjZEOy5rL1Y6Ljg7RzpiZzAzOWFdQWBzOSRBZVxiOmgiNC9Mbz1OI2cjc01kL29gMV5dYV8tWlEqWn4+ZW5kc3RyZWFtCmVuZG9iagoxMCAwIG9iago8PAovRmlsdGVyIFsgL0FTQ0lJODVEZWNvZGUgL0ZsYXRlRGVjb2RlIF0gL0xlbmd0aCAxMzAKPj4Kc3RyZWFtCkdhcFFoMEU9RiwwVVxIM1RccE5ZVF5RS2s/dGM+SVAsO1cjVTFeMjNpaFBFTV8/Q1c0S0lTaTkwTWpHXjIsRlMjPFI7IkI5TVxZQlo7UFg2OVs2QmRhdE0iNDsrTGlMSj4xOWMsKSxPYVUyM1BYTz1aKHMvV15QTz5RP0RyKU0lfj5lbmRzdHJlYW0KZW5kb2JqCjExIDAgb2JqCjw8Ci9GaWx0ZXIgWyAvQVNDSUk4NURlY29kZSAvRmxhdGVEZWNvZGUgXSAvTGVuZ3RoIDIyNwo+PgpzdHJlYW0KR2FyVzJibU08QSY7OUw5YD5obFNQRzM6PG9kJzM8TlpzLmRbPzM7UnEqRm9PVkgkR1woNypjYkdKPCREV0hkPCMiZnFpPT43UjVqJ11BVEkqK0ZcXyhhUFplOkg7b2UvZjchMWlJT1pXT1dmZXFdIWJGWEZjL1AvWlNfVm1rYjE/T21CSmtjbzJDQXVmI0pCaixybjxLbCg0Pjc8WTVibjkuNlxfTGIkRj0rI0o9MVwnXXAlJiIrUUI6RFMpKC1IYFlmQC5mYCIucXVCKDVbL1ZGKVZMO0ZoXXJXJT1LYkw4fj5lbmRzdHJlYW0KZW5kb2JqCnhyZWYKMCAxMgowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDAwMDAwNjEgMDAwMDAgbiAKMDAwMDAwMDA5MiAwMDAwMCBuIAowMDAwMDAwMTk5IDAwMDAwIG4gCjAwMDAwMDA0MDIgMDAwMDAgbiAKMDAwMDAwMDYwNiAwMDAwMCBuIAowMDAwMDAwODEwIDAwMDAwIG4gCjAwMDAwMDA4NzggMDAwMDAgbiAKMDAwMDAwMTEzOSAwMDAwMCBuIAowMDAwMDAxMjEwIDAwMDAwIG4gCjAwMDAwMDE0MzYgMDAwMDAgbiAKMDAwMDAwMTY1NyAwMDAwMCBuIAp0cmFpbGVyCjw8Ci9JRCAKWzw3YzY4ZmU3MTAwZmJhN2Y5OWNiZmI3YTMxODczMDIxMT48N2M2OGZlNzEwMGZiYTdmOTljYmZiN2EzMTg3MzAyMTE+XQolIFJlcG9ydExhYiBnZW5lcmF0ZWQgUERGIGRvY3VtZW50IC0tIGRpZ2VzdCAob3BlbnNvdXJjZSkKCi9JbmZvIDcgMCBSCi9Sb290IDYgMCBSCi9TaXplIDEyCj4+CnN0YXJ0eHJlZgoxOTc1CiUlRU9GCg=='

      route.fulfill({
        status: 200,
        contentType: 'application/pdf',
        body: Buffer.from(mockPdfBase64, 'base64'),
      })
    })
  }

  test('Claim-level veracity breakdown renders with clickable PDF provenance triggers and accessible viewer', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/research')

    // 1. Verify Claim-level breakdown headers
    await expect(page.locator('text=Empirical Claim-Level Veracity & Provenance')).toBeVisible()
    await expect(page.locator('text=Self-attention computational complexity is quadratic O(N^2 * D)')).toBeVisible()
    await expect(page.locator('text=supported (95%)')).toBeVisible()
    await expect(page.locator('text=partially supported (65%)')).toBeVisible()

    // 2. Click citation provenance button to open PDF viewer
    const openCitationBtn = page.getByRole('button', { name: /Open Transformer_Attention_Mechanisms\.pdf \(p\. 3\)/i })
    await expect(openCitationBtn).toBeVisible()
    await openCitationBtn.click()

    // 3. Verify PDF Viewer Modal opens with dialog accessibility attributes
    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()
    await expect(modal).toHaveAttribute('aria-modal', 'true')
    await expect(page.locator('#pdf-viewer-title')).toContainText('Transformer_Attention_Mechanisms.pdf')
    await expect(page.locator('text=Evidence Provenance')).toBeVisible()
    await expect(page.locator('text=Verified Research Claim')).toBeVisible()
    await expect(page.locator('text=Cited Source Passage')).toBeVisible()
    await expect(page.locator('p:has-text("Self-attention computational complexity")').first()).toBeVisible()

    // 4. Verify Canvas and Passage Highlight Overlay
    await expect(page.locator('canvas')).toBeVisible({ timeout: 10000 })
    await expect(page.locator('text=Passage Highlighted')).toBeVisible({ timeout: 10000 })
    await expect(page.locator('.bg-yellow-300\\/40').first()).toBeVisible()

    // 5. Verify Zoom Controls
    const zoomInBtn = page.getByTitle(/Zoom In/i)
    await zoomInBtn.click()
    await expect(page.getByTitle(/Reset Zoom/i)).toHaveText('150%')

    const zoomOutBtn = page.getByTitle(/Zoom Out/i)
    await zoomOutBtn.click()
    await expect(page.getByTitle(/Reset Zoom/i)).toHaveText('125%')

    // 6. Verify Direct Page Jump Input
    const pageInput = page.getByLabel('Jump to page')
    await expect(pageInput).toHaveValue('3')
    await pageInput.fill('2')
    await pageInput.press('Enter')
    await expect(pageInput).toHaveValue('2')
    await expect(page.locator('text=Page 2 of 3')).toBeVisible()

    // 7. Verify Close Modal
    const closeBtn = page.getByTitle(/Close Viewer/i)
    await closeBtn.click()
    await expect(modal).not.toBeVisible()
  })

  test('Evidence source card button opens PDF viewer directly at cited page', async ({ page }) => {
    await authenticateSession(page)
    await setupApiMocks(page)

    await page.goto('/research')

    // Find the source button in Evidence Sources (exact match to distinguish from the claim button)
    const sourceBtn = page.getByRole('button', { name: 'Transformer_Attention_Mechanisms.pdf (p. 3)', exact: true })
    await expect(sourceBtn).toBeVisible()
    await sourceBtn.click()

    // Verify modal opens with document metadata
    const modal = page.locator('div[role="dialog"]')
    await expect(modal).toBeVisible()
    await expect(page.locator('text=Evidence Provenance')).toBeVisible()
    await expect(page.getByTitle(/Close Viewer/i)).toBeVisible()

    // Close via Escape key
    await page.keyboard.press('Escape')
    await expect(modal).not.toBeVisible()
  })
})
