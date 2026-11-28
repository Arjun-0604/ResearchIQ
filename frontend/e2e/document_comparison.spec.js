import { test, expect } from '@playwright/test'

test.describe('ResearchIQ — Phase 5 Stage 1 Document Comparison', () => {
  const mockUser = {
    id: '66d01234567890abcdef1234',
    name: 'Dr. Comparison Tester',
    email: 'comp.tester@example.com',
  }
  const mockToken = 'mock-jwt-token-phase5-comparison'

  const mockDocs = [
    {
      id: 'doc-001',
      original_filename: 'Attention_Is_All_You_Need.pdf',
      file_size: 2097152,
      page_count: 15,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
    {
      id: 'doc-002',
      original_filename: 'LSTM_Sequence_Learning.pdf',
      file_size: 1572864,
      page_count: 12,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
    {
      id: 'doc-003',
      original_filename: 'BERT_Pretraining.pdf',
      file_size: 3145728,
      page_count: 16,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
    {
      id: 'doc-004',
      original_filename: 'GPT_Foundations.pdf',
      file_size: 2500000,
      page_count: 14,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
    {
      id: 'doc-005',
      original_filename: 'T5_Text_To_Text.pdf',
      file_size: 1800000,
      page_count: 20,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
    {
      id: 'doc-006',
      original_filename: 'Sixth_Extra_Paper.pdf',
      file_size: 1200000,
      page_count: 8,
      status: 'ready',
      created_at: new Date().toISOString(),
    },
  ]

  const mockComparisonSuccess = {
    overview: 'A deep comparative study of attention-based and recurrent sequence models.',
    research_problem: 'How to scale sequence representations without computational bottlenecks.',
    methodology_comparison: 'Empirical translation benchmarks versus theoretical recurrent state proofs.',
    approach: 'Scaled dot-product attention versus gated recurrent memory cells.',
    datasets: 'WMT 2014 English-to-German and English-to-French benchmarks.',
    results_comparison: 'Transformers achieve 28.4 BLEU score, surpassing recurrent baselines by 2.0+ BLEU.',
    similarities: [
      'Both architectures map variable-length input sequences to target sequences.',
      'Both utilize backpropagation through compute graphs for weight updates.',
    ],
    differences: [
      'Self-attention parallelizes full sequences while LSTMs require sequential temporal step unrolling.',
      'Attention computational footprint scales O(N^2) whereas LSTM scales O(N).',
    ],
    contradictions_or_conflicts: [
      'Disagreement on whether quadratic attention complexity is viable for ultra-long context documents.',
    ],
    key_takeaways: 'Transformers offer superior throughput and representation capacity, while recurrent models preserve minimal memory states.',
    documents: [
      { id: 'doc-001', filename: 'Attention_Is_All_You_Need.pdf', page_count: 15 },
      { id: 'doc-002', filename: 'LSTM_Sequence_Learning.pdf', page_count: 12 },
    ],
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
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ documents: 6, research_tasks: 0, messages: 0, conversations: 0 }) })
    })

    await page.route(/\/api\/documents\/?(\?.*)?$/, async (route) => {
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDocs) })
    })
  })

  test('Test 1: Selecting two documents surfaces Compare button with selection count', async ({ page }) => {
    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    // Initial state: Compare button is not visible
    const compareBtn = page.getByRole('button', { name: /Compare Selected/i })
    await expect(compareBtn).not.toBeVisible()

    // Select first document
    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')
    await expect(selectCheckboxes.first()).toBeVisible()
    await selectCheckboxes.nth(0).click()

    // Still not visible with 1 document
    await expect(compareBtn).not.toBeVisible()

    // Select second document
    await selectCheckboxes.nth(1).click()

    // Now Compare Selected (2) is visible
    await expect(compareBtn).toBeVisible()
    await expect(compareBtn).toContainText('Compare Selected (2)')
  })

  test('Test 2: Enforces maximum of five documents selection limit', async ({ page }) => {
    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')

    // Select first 5 documents
    for (let i = 0; i < 5; i++) {
      await selectCheckboxes.nth(i).click()
    }

    const compareBtn = page.getByRole('button', { name: /Compare Selected/i })
    await expect(compareBtn).toContainText('Compare Selected (5)')

    // Attempt to select 6th document
    await selectCheckboxes.nth(5).click()

    // Selection remains capped at 5 and toast warning appears
    await expect(compareBtn).toContainText('Compare Selected (5)')
    await expect(page.getByText(/maximum of 5 documents/i).first()).toBeVisible()
  })

  test('Test 3: Comparison modal renders all 10 schema sections and document badges on success', async ({ page }) => {
    let requestPayload = null
    await page.route('**/api/documents/compare', async (route) => {
      requestPayload = route.request().postDataJSON()
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockComparisonSuccess),
      })
    })

    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')
    await selectCheckboxes.nth(0).click()
    await selectCheckboxes.nth(1).click()

    const compareBtn = page.getByRole('button', { name: /Compare Selected/i })
    await compareBtn.click()

    // Verify modal title
    await expect(page.getByRole('heading', { name: 'Multi-Document Comparison' })).toBeVisible()

    // Verify compared document chips
    await expect(page.getByText(/Comparing \(2\):/i)).toBeVisible()
    await expect(page.getByRole('dialog').getByText('Attention_Is_All_You_Need.pdf')).toBeVisible()
    await expect(page.getByRole('dialog').getByText('LSTM_Sequence_Learning.pdf')).toBeVisible()

    // Verify all 10 schema sections are rendered without 'N/A'
    await expect(page.getByText('Executive Overview')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.overview)).toBeVisible()

    await expect(page.getByText('Research Problem')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.research_problem)).toBeVisible()

    await expect(page.getByText('Methodology Comparison')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.methodology_comparison)).toBeVisible()

    await expect(page.getByText('Architectural Approach')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.approach)).toBeVisible()

    await expect(page.getByText('Datasets & Benchmarks')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.datasets)).toBeVisible()

    await expect(page.getByText('Results & Metrics Comparison')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.results_comparison)).toBeVisible()

    await expect(page.getByText('Key Similarities')).toBeVisible()
    await expect(page.getByText('Both architectures map variable-length input sequences to target sequences.')).toBeVisible()

    await expect(page.getByText('Key Differences')).toBeVisible()
    await expect(page.getByText('Self-attention parallelizes full sequences while LSTMs require sequential temporal step unrolling.')).toBeVisible()

    await expect(page.getByText('Contradictions & Conflicting Findings')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.contradictions_or_conflicts[0])).toBeVisible()

    await expect(page.getByText('Key Takeaways')).toBeVisible()
    await expect(page.getByText(mockComparisonSuccess.key_takeaways)).toBeVisible()

    // Verify request payload was exact
    expect(requestPayload).toEqual({ document_ids: ['doc-001', 'doc-002'] })

    // Close dialog
    await page.getByLabel('Close comparison dialog').click()
    await expect(page.getByRole('heading', { name: 'Multi-Document Comparison' })).not.toBeVisible()
  })

  test('Test 4: Displays descriptive error when backend rejects unready document', async ({ page }) => {
    await page.route('**/api/documents/compare', async (route) => {
      route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: "Document 'LSTM_Sequence_Learning.pdf' is still processing (chunking). Please wait until indexing completes before comparing.",
        }),
      })
    })

    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')
    await selectCheckboxes.nth(0).click()
    await selectCheckboxes.nth(1).click()

    await page.getByRole('button', { name: /Compare Selected/i }).click()

    // Verify specific error message is surfaced in toast
    await expect(
      page.getByText(/is still processing \(chunking\)/i)
    ).toBeVisible()

    // Modal closes gracefully on error
    await expect(page.getByRole('heading', { name: 'Multi-Document Comparison' })).not.toBeVisible()
  })

  test('Test 5: Handles empty/unavailable response sections with clear fallback messages', async ({ page }) => {
    const partialComparison = {
      overview: 'Only high-level overview available.',
      research_problem: '',
      methodology_comparison: '',
      approach: '',
      datasets: '',
      results_comparison: '',
      similarities: [],
      differences: [],
      contradictions_or_conflicts: [],
      key_takeaways: 'Basic takeaways.',
      documents: [
        { id: 'doc-001', filename: 'Attention_Is_All_You_Need.pdf', page_count: 15 },
        { id: 'doc-002', filename: 'LSTM_Sequence_Learning.pdf', page_count: 12 },
      ],
    }

    await page.route('**/api/documents/compare', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(partialComparison),
      })
    })

    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')
    await selectCheckboxes.nth(0).click()
    await selectCheckboxes.nth(1).click()
    await page.getByRole('button', { name: /Compare Selected/i }).click()

    await expect(page.getByText('Only high-level overview available.')).toBeVisible()

    // Check that empty sections display the clear fallback message rather than raw 'N/A'
    const fallbackTexts = page.getByText('Information not provided in source excerpts.')
    expect(await fallbackTexts.count()).toBeGreaterThanOrEqual(4)

    await expect(page.getByText('No specific similarities identified in source excerpts.')).toBeVisible()
    await expect(page.getByText('No specific differences identified in source excerpts.')).toBeVisible()
    await expect(page.getByText('No opposing or contradictory findings identified across papers.')).toBeVisible()
  })

  // 3-page synthetic PDF containing extractable text matching the cited passage
  const mockPdfBase64 =
    'JVBERi0xLjMKJZOMi54gUmVwb3J0TGFiIEdlbmVyYXRlZCBQREYgZG9jdW1lbnQgKG9wZW5zb3VyY2UpCjEgMCBvYmoKPDwKL0YxIDIgMCBSCj4+CmVuZG9iagoyIDAgb2JqCjw8Ci9CYXNlRm9udCAvSGVsdmV0aWNhIC9FbmNvZGluZyAvV2luQW5zaUVuY29kaW5nIC9OYW1lIC9GMSAvU3VidHlwZSAvVHlwZTEgL1R5cGUgL0ZvbnQKPj4KZW5kb2JqCjMgMCBvYmoKPDwKL0NvbnRlbnRzIDkgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNCAwIG9iago8PAovQ29udGVudHMgMTAgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNSAwIG9iago8PAovQ29udGVudHMgMTEgMCBSIC9NZWRpYUJveCBbIDAgMCA1OTUuMjc1NiA4NDEuODg5OCBdIC9QYXJlbnQgOCAwIFIgL1Jlc291cmNlcyA8PAovRm9udCAxIDAgUiAvUHJvY1NldCBbIC9QREYgL1RleHQgL0ltYWdlQiAvSW1hZ2VDIC9JbWFnZUkgXQo+PiAvUm90YXRlIDAgL1RyYW5zIDw8Cgo+PiAKICAvVHlwZSAvUGFnZQo+PgplbmRvYmoKNiAwIG9iago8PAovUGFnZU1vZGUgL1VzZU5vbmUgL1BhZ2VzIDggMCBSIC9UeXBlIC9DYXRhbG9nCj4+CmVuZG9iago3IDAgb2JqCjw8Ci9BdXRob3IgKGFub255bW91cykgL0NyZWF0aW9uRGF0ZSAoRDoyMDI2MTEwNzIyMzczOCswNScwMCcpIC9DcmVhdG9yIChhbm9ueW1vdXMpIC9LZXl3b3JkcyAoKSAvTW9kRGF0ZSAoRDoyMDI2MTEwNzIyMzczOCswNScwMCcpIC9Qcm9kdWNlciAoUmVwb3J0TGFiIFBERiBMaWJyYXJ5IC0gXChvcGVuc291cmNlXCkpIAogIC9TdWJqZWN0ICh1bnNwZWNpZmllZCkgL1RpdGxlICh1bnRpdGxlZCkgL1RyYXBwZWQgL0ZhbHNlCj4+CmVuZG9iago4IDAgb2JqCjw8Ci9Db3VudCAzIC9LaWRzIFsgMyAwIFIgNCAwIFIgNSAwIFIgXSAvVHlwZSAvUGFnZXMKPj4KZW5kb2JqCjkgMCBvYmoKPDwKL0ZpbHRlciBbIC9BU0NJSTg1RGVjb2RlIC9GbGF0ZURlY29kZSBdIC9MZW5ndGggMTM2Cj4+CnN0cmVhbQpHYXBRaDBFPUYsMFVcSDNUXHBOWVReUUtrP3RjPklQLDtXI1UxXjIzaWhQRU1fP0NXNEtJU2k5ME1qR14yLEZTIzxSOyJCOU1cWUJacjZEOy5rL1Y6Ljg7RzpiZzAzOWFdQWBzOSRBZVxiOmgiNC9Mbz1OI2cjc01kL29gMV5dYV8tWlEqWn4+ZW5kc3RyZWFtCmVuZG9iagoxMCAwIG9iago8PAovRmlsdGVyIFsgL0FTQ0lJODVEZWNvZGUgL0ZsYXRlRGVjb2RlIF0gL0xlbmd0aCAxMzAKPj4Kc3RyZWFtCkdhcFFoMEU9RiwwVVxIM1RccE5ZVF5RS2s/dGM+SVAsO1cjVTFeMjNpaFBFTV8/Q1c0S0lTaTkwTWpHXjIsRlMjPFI7IkI5TVxZQlo7UFg2OVs2QmRhdE0iNDsrTGlMSj4xOWMsKSxPYVUyM1BYTz1aKHMvV15QTz5RP0RyKU0lfj5lbmRzdHJlYW0KZW5kb2JqCjExIDAgb2JqCjw8Ci9GaWx0ZXIgWyAvQVNDSUk4NURlY29kZSAvRmxhdGVEZWNvZGUgXSAvTGVuZ3RoIDIyNwo+PgpzdHJlYW0KR2FyVzJibU08QSY7OUw5YD5obFNQRzM6PG9kJzM8TlpzLmRbPzM7UnEqRm9PVkgkR1woNypjYkdKPCREV0hkPCMiZnFpPT43UjVqJ11BVEkqK0ZcXyhhUFplOkg7b2UvZjchMWlJT1pXT1dmZXFdIWJGWEZjL1AvWlNfVm1rYjE/T21CSmtjbzJDQXVmI0pCaixybjxLbCg0Pjc8WTVibjkuNlxfTGIkRj0rI0o9MVwnXXAlJiIrUUI6RFMpKC1IYFlmQC5mYCIucXVCKDVbL1ZGKVZMO0ZoXXJXJT1LYkw4fj5lbmRzdHJlYW0KZW5kb2JqCnhyZWYKMCAxMgowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDAwMDAwNjEgMDAwMDAgbiAKMDAwMDAwMDA5MiAwMDAwMCBuIAowMDAwMDAwMTk5IDAwMDAwIG4gCjAwMDAwMDA0MDIgMDAwMDAgbiAKMDAwMDAwMDYwNiAwMDAwMCBuIAowMDAwMDAwODEwIDAwMDAwIG4gCjAwMDAwMDA4NzggMDAwMDAgbiAKMDAwMDAwMTEzOSAwMDAwMCBuIAowMDAwMDAxMjEwIDAwMDAwIG4gCjAwMDAwMDE0MzYgMDAwMDAgbiAKMDAwMDAwMTY1NyAwMDAwMCBuIAp0cmFpbGVyCjw8Ci9JRCAKWzw3YzY4ZmU3MTAwZmJhN2Y5OWNiZmI3YTMxODczMDIxMT48N2M2OGZlNzEwMGZiYTdmOTljYmZiN2EzMTg3MzAyMTE+XQolIFJlcG9ydExhYiBnZW5lcmF0ZWQgUERGIGRvY3VtZW50IC0tIGRpZ2VzdCAob3BlbnNvdXJjZSkKCi9JbmZvIDcgMCBSCi9Sb290IDYgMCBSCi9TaXplIDEyCj4+CnN0YXJ0eHJlZgoxOTc1CiUlRU9GCg=='

  const mockStructuredComparisonSuccess = {
    overview: 'A deep comparative study of attention-based and recurrent sequence models.',
    research_problem: 'How to scale sequence representations without computational bottlenecks.',
    methodology_comparison: 'Empirical translation benchmarks versus theoretical recurrent state proofs.',
    approach: 'Scaled dot-product attention versus gated recurrent memory cells.',
    datasets: 'WMT 2014 English-to-German and English-to-French benchmarks.',
    results_comparison: 'Transformers achieve 28.4 BLEU score, surpassing recurrent baselines by 2.0+ BLEU.',
    similarities: [
      'Both architectures map variable-length input sequences to target sequences.',
    ],
    differences: [
      'The Transformer model achieves a 28.4 BLEU score on English-to-German.',
    ],
    contradictions_or_conflicts: [
      'Disagreement on whether quadratic attention complexity is viable for ultra-long context documents.',
    ],
    key_takeaways: 'Transformers offer superior throughput and representation capacity, while recurrent models preserve minimal memory states.',
    documents: [
      { id: 'doc-001', filename: 'Attention_Is_All_You_Need.pdf', page_count: 15 },
      { id: 'doc-002', filename: 'LSTM_Sequence_Learning.pdf', page_count: 12 },
    ],
    structured_similarities: [
      {
        text: 'Both architectures map variable-length input sequences to target sequences.',
        verification_status: 'supported',
        claim_type: 'comparative_analysis',
        numerical_status: 'not_applicable',
        citations: [
          {
            document_id: 'doc-001',
            document_name: 'Attention_Is_All_You_Need.pdf',
            page: 2,
            chunk_id: 'doc-001_2',
            evidence_excerpt: 'Both architectures map sequences to variable target sequences.',
            passage_text: 'Both architectures map sequences to variable target sequences.',
            anchor_phrase: 'map variable-length input sequences',
            confidence: 0.92,
            status: 'supported',
          },
        ],
        explanation: 'Directly supported by source evidence.',
      },
    ],
    structured_differences: [
      {
        text: 'The Transformer model achieves a 28.4 BLEU score on English-to-German.',
        verification_status: 'supported',
        claim_type: 'reported_result',
        numerical_status: 'verified',
        citations: [
          {
            document_id: 'doc-001',
            document_name: 'Attention_Is_All_You_Need.pdf',
            page: 3,
            chunk_id: 'doc-001_3',
            evidence_excerpt: 'The Transformer model achieves a 28.4 BLEU score on English-to-German translation benchmark.',
            passage_text: 'The Transformer model achieves a 28.4 BLEU score on English-to-German translation benchmark.',
            anchor_phrase: '28.4 BLEU score',
            confidence: 0.96,
            status: 'supported',
          },
        ],
        explanation: 'Directly supported by source evidence.',
      },
    ],
    structured_contradictions: [
      {
        text: 'Disagreement on whether quadratic attention complexity is viable for ultra-long context documents.',
        verification_status: 'partially_supported',
        claim_type: 'comparative_analysis',
        numerical_status: 'not_applicable',
        citations: [
          {
            document_id: 'doc-002',
            document_name: 'LSTM_Sequence_Learning.pdf',
            page: 5,
            chunk_id: 'doc-002_5',
            evidence_excerpt: 'Memory consumption becomes prohibitive under extreme sequence lengths.',
            passage_text: 'Memory consumption becomes prohibitive under extreme sequence lengths.',
            anchor_phrase: 'Memory consumption becomes prohibitive',
            confidence: 0.65,
            status: 'partially_supported',
          },
        ],
        explanation: 'Partially supported by source evidence.',
      },
    ],
    verification: {
      total_claims: 3,
      supported_claims: 2,
      partially_supported_claims: 1,
      unsupported_claims: 0,
      grounding_score: 83.3,
    },
  }

  test('Test 6: Renders grounding verification banner and interactive citation chips for structured claims', async ({ page }) => {
    await page.route('**/api/documents/compare', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockStructuredComparisonSuccess),
      })
    })

    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')
    await selectCheckboxes.nth(0).click()
    await selectCheckboxes.nth(1).click()

    const compareBtn = page.getByRole('button', { name: /Compare Selected/i })
    await compareBtn.click()

    // 1. Verify Grounding Verification Banner is rendered
    const banner = page.getByTestId('comparison-verification-banner')
    await expect(banner).toBeVisible()
    await expect(page.getByTestId('grounding-score-badge')).toContainText('83.3% Grounded')
    await expect(banner.getByText('2 Supported')).toBeVisible()
    await expect(banner.getByText('1 Partial')).toBeVisible()

    // 2. Verify claim verification badges
    const supportedBadges = page.getByTestId('claim-status-supported')
    expect(await supportedBadges.count()).toBeGreaterThanOrEqual(2)

    const partialBadges = page.getByTestId('claim-status-partial')
    expect(await partialBadges.count()).toBeGreaterThanOrEqual(1)

    // 3. Verify metrics verified badge on numerical claim
    await expect(page.getByTestId('claim-metric-verified')).toBeVisible()

    // 4. Verify citation chips with document name and page number
    const citationChips = page.getByTestId('comparison-citation-chip')
    expect(await citationChips.count()).toBe(3)
    await expect(citationChips.nth(0)).toContainText('Attention_Is_All_You_Need.pdf')
    await expect(citationChips.nth(0)).toContainText('p. 2')
    await expect(citationChips.nth(1)).toContainText('Attention_Is_All_You_Need.pdf')
    await expect(citationChips.nth(1)).toContainText('p. 3')
    await expect(citationChips.nth(2)).toContainText('LSTM_Sequence_Learning.pdf')
    await expect(citationChips.nth(2)).toContainText('p. 5')
  })

  test('Test 7: Clicking citation chip opens PDFViewerModal with deep-linked page and preserves comparison modal upon close', async ({ page }) => {
    await page.route('**/api/documents/compare', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockStructuredComparisonSuccess),
      })
    })

    // Mock PDF file fetch for PDFViewerModal
    await page.route('**/api/documents/**/file', async (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/pdf',
        body: Buffer.from(mockPdfBase64, 'base64'),
      })
    })

    await page.goto('/documents')
    await page.waitForLoadState('networkidle')

    const selectCheckboxes = page.locator('input[type="checkbox"][aria-label^="Select document"]')
    await selectCheckboxes.nth(0).click()
    await selectCheckboxes.nth(1).click()

    await page.getByRole('button', { name: /Compare Selected/i }).click()

    // Find and click the citation chip for page 3
    const chipPage3 = page.getByTestId('comparison-citation-chip').filter({ hasText: 'p. 3' })
    await expect(chipPage3).toBeVisible()
    await chipPage3.click()

    // Verify PDFViewerModal opens with document title and target page
    const pdfModal = page.locator('#pdf-viewer-title')
    await expect(pdfModal).toBeVisible()
    await expect(pdfModal).toContainText('Attention_Is_All_You_Need.pdf')

    // Verify page input is set to initialPage (3)
    const pageInput = page.locator('input[aria-label="Jump to page"]')
    await expect(pageInput).toHaveValue('3')

    // Close the PDF Viewer modal
    const closePdfBtn = page.getByLabel('Close Viewer')
    await expect(closePdfBtn).toBeVisible()
    await closePdfBtn.click()

    // Verify PDF viewer is closed
    await expect(pdfModal).not.toBeVisible()

    // CRITICAL: Verify Comparison Modal remains open and preserved without data loss
    await expect(page.getByRole('heading', { name: 'Multi-Document Comparison' })).toBeVisible()
    await expect(page.getByTestId('comparison-verification-banner')).toBeVisible()
    await expect(page.getByText('Executive Overview')).toBeVisible()

    // Finally, closing comparison modal works cleanly
    await page.getByLabel('Close comparison dialog').click()
    await expect(page.getByRole('heading', { name: 'Multi-Document Comparison' })).not.toBeVisible()
  })
})
