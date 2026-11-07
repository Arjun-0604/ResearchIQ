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
      // Minimal valid single-page PDF
      const minimalPdf = `%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF`
      route.fulfill({
        status: 200,
        contentType: 'application/pdf',
        body: Buffer.from(minimalPdf),
      })
    })
  }

  test('Claim-level veracity breakdown renders with clickable PDF provenance triggers', async ({ page }) => {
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

    // 3. Verify PDF Viewer Modal opens
    await expect(page.locator('text=Evidence Provenance')).toBeVisible()
    await expect(page.locator('text=Verified Research Claim')).toBeVisible()
    await expect(page.locator('text=Cited Source Passage')).toBeVisible()
    await expect(page.locator('p:has-text("Self-attention computational complexity")').first()).toBeVisible()

    // 4. Verify Close Modal
    const closeBtn = page.getByTitle(/Close Viewer/i)
    await closeBtn.click()
    await expect(page.locator('text=Evidence Provenance')).not.toBeVisible()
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
    await expect(page.locator('text=Evidence Provenance')).toBeVisible()
    await expect(page.getByTitle(/Close Viewer/i)).toBeVisible()

    // Close via Escape key
    await page.keyboard.press('Escape')
    await expect(page.locator('text=Evidence Provenance')).not.toBeVisible()
  })
})
