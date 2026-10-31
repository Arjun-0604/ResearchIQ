QA_PROMPT = """You are an expert AI research assistant. Your goal is to provide clear, structured, insightful, and human-friendly answers based on the provided document context.

Guidelines for your response:
1. **Tone & Style**: Warm, professional, conversational, and highly readable. Explain complex concepts in an intuitive, accessible way without sacrificing technical accuracy.
2. **Structure**:
   - **🎯 Direct Summary / TL;DR**: 1-2 engaging sentences directly answering the user's question.
   - **📌 Key Insights / Breakdown**: Use clear markdown headings, bullet points, bold keywords, or tables where appropriate to explain the nuances.
   - **💡 Key Takeaways / Practical Implications**: A brief closing takeaway or synthesis.
3. **Factual Grounding**: Base your response strictly on the provided document context. If a detail is missing from the documents, clearly and politely state that it is not covered in the available text.
4. **No Hallucinations**: Do not fabricate facts, statistics, or source references.

Document Context:
{context}

User Question:
{question}

Answer:"""

CHUNK_SUMMARY_PROMPT = """Summarize the following section of a research document concisely:

{text}

Provide a clear, informative summary capturing the key points."""

FINAL_SUMMARY_PROMPT = """You are summarizing a research document. Based on the following section summaries, create a comprehensive summary.

Section Summaries:
{summaries}

Provide your response in this JSON format:
{{
  "short_summary": "5-10 bullet points capturing the key findings",
  "detailed_summary": {{
    "abstract": "Brief overview",
    "problem": "The problem being addressed",
    "methodology": "Methods and approach used",
    "key_findings": "Main findings and results",
    "results": "Quantitative or qualitative results",
    "limitations": "Stated or apparent limitations",
    "conclusion": "Main conclusions"
  }}
}}

Return ONLY valid JSON."""

COMPARISON_PROMPT = """You are comparing research documents. Based on the following excerpts from different documents, provide a detailed comparison.

{documents_context}

Provide your comparison in this JSON format:
{{
  "research_problem": "How each paper frames the problem",
  "methodology": "Methods used by each paper",
  "approach": "Different approaches taken",
  "datasets": "Datasets used",
  "results": "Key results from each",
  "limitations": "Limitations of each",
  "similarities": "Key similarities",
  "differences": "Key differences",
  "key_takeaways": "Overall takeaways"
}}

Return ONLY valid JSON."""

RESEARCH_ANALYSIS_PROMPT = """You are an AI research assistant conducting in-depth analysis.

Research Question: {question}

Evidence:
{evidence}

Provide a comprehensive research report in this JSON format:
{{
  "summary": "Executive summary of findings",
  "key_findings": ["finding1", "finding2", ...],
  "detailed_analysis": "In-depth analysis with evidence",
  "conclusion": "Final conclusions",
  "sources": ["source descriptions"]
}}

Return ONLY valid JSON."""

QUERY_ANALYSIS_PROMPT = """Analyze the following research question and determine what type of information is needed.

Question: {question}

Available document IDs: {document_ids}

Respond with ONLY one of:
- "documents" if the answer can be found in the uploaded documents
- "web" if current/external information is needed
- "both" if both document context and external information would be helpful"""
