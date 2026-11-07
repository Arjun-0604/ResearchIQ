import re
import numpy as np
from typing import Any
from app.ai.embeddings import get_embeddings


def _split_into_claims(text: str) -> list[str]:
    """
    Splits an answer into discrete claim sentences, filtering out markdown noise,
    section headers, and greetings, while deduplicating repeated statements.
    """
    if not text:
        return []

    # Strip code blocks
    clean_text = re.sub(r"```[\s\S]*?```", "", text)
    lines = clean_text.split("\n")
    sentences = []
    seen = set()

    ignore_headers = (
        "executive summary", "executive answer", "detailed findings", "detailed breakdown",
        "key implications", "conclusion", "sources referenced", "source attribution",
        "tldr", "tl;dr"
    )

    refusal_phrases = (
        "insufficient information",
        "cannot be answered",
        "not enough information",
        "no relevant information",
        "provided documents do not contain",
        "does not mention",
        "not mentioned in the provided",
        "no information provided",
    )

    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Remove markdown bold/italic decorators
        line = re.sub(r"[*_~`]", "", line)
        # Remove list markers
        line = re.sub(r"^[-*•\d+.)]\s+", "", line)
        line = re.sub(r"^[#]+\s+", "", line)

        # Skip section headings
        clean_header_check = line.lower().strip().rstrip(":")
        if clean_header_check in ignore_headers:
            continue

        # Split on sentence boundaries (. ! ?)
        parts = re.split(r"(?<=[.!?])\s+", line)
        for p in parts:
            p_clean = p.strip()
            # Ignore short fragments, questions, empty strings, or standard refusal responses
            if len(p_clean) > 20 and not p_clean.endswith("?"):
                norm = re.sub(r"\s+", " ", p_clean.lower())
                if any(rp in norm for rp in refusal_phrases):
                    continue
                if norm not in seen:
                    seen.add(norm)
                    sentences.append(p_clean)

    return sentences


def _extract_numbers(text: str) -> set[str]:
    """
    Extracts and normalizes numerical values and percentages from text for fact verification.
    """
    if not text:
        return set()
    raw_nums = re.findall(r"\b\d+(?:[.,]\d+)*%?\b", text)
    normalized = set()
    for n in raw_nums:
        clean = n.replace(",", "").rstrip("%").strip()
        if clean:
            normalized.add(clean)
            try:
                val = float(clean)
                if val.is_integer():
                    normalized.add(str(int(val)))
            except ValueError:
                pass
    return normalized


def _extract_anchor_phrase(passage: str, claim: str) -> str:
    """
    Extracts a high-salience search anchor phrase (5 to 10 words) from the source passage
    that best corresponds to the claim text, suitable for PDF.js text layer matching.
    """
    if not passage:
        return ""

    # Split passage into sentence/clause candidates
    sentences = [s.strip() for s in re.split(r"(?<=[.!?\n])\s+", passage) if len(s.strip()) > 15]
    if not sentences:
        words = passage.strip().split()
        return " ".join(words[:min(8, len(words))])

    claim_words = set(re.findall(r"\w+", claim.lower()))
    best_sent = sentences[0]
    best_overlap = -1

    for s in sentences:
        s_words = set(re.findall(r"\w+", s.lower()))
        overlap = len(claim_words & s_words)
        if overlap > best_overlap:
            best_overlap = overlap
            best_sent = s

    # Extract first 6-10 words of the best sentence
    clean_sent = re.sub(r"^[•\-*\d+.)]\s+", "", best_sent).strip()
    words = clean_sent.split()
    return " ".join(words[:min(8, len(words))])


def verify_answer_citations(
    answer: str,
    sources: list[dict[str, Any]],
    context_chunks: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """
    Performs evidence-based citation verification on generated answers.
    Evaluates claims against retrieved source chunk passages using a hybrid of
    dense semantic embeddings and lexical keyword overlap.
    """
    claims = _split_into_claims(answer)
    if not claims:
        return {
            "verified": True,
            "verification_score": 100.0,
            "total_claims": 0,
            "supported_claims": 0,
            "partially_supported_claims": 0,
            "unsupported_claims": 0,
            "claims": [],
        }

    # Prepare evidence passages
    evidence_items = []
    if context_chunks:
        for c in context_chunks:
            p = c.get("page", 1)
            evidence_items.append({
                "document": c.get("document", "Unknown"),
                "page": 1 if p == 0 else p,
                "chunk_id": c.get("chunk_id", 0),
                "document_id": c.get("document_id"),
                "content": c.get("content", "")
            })
    elif sources:
        for s in sources:
            p = s.get("page", 1)
            evidence_items.append({
                "document": s.get("document", "Unknown"),
                "page": 1 if p == 0 else p,
                "chunk_id": s.get("chunk_id", 0),
                "document_id": s.get("document_id"),
                "content": s.get("content") or s.get("passage_text") or s.get("text", "")
            })

    # If no evidence chunks exist at all
    if not evidence_items or all(not e.get("content") for e in evidence_items):
        claim_results = []
        for c_idx, c in enumerate(claims):
            claim_results.append({
                "claim_id": f"claim_{c_idx+1}",
                "claim": c,
                "status": "unsupported",
                "confidence": 0.0,
                "best_match": None,
                "source_document": None,
                "source_page": None,
                "source_excerpt": None,
                "document_id": None,
                "chunk_id": None,
                "passage_text": None,
                "anchor_phrase": None,
                "char_offset": None
            })
        return {
            "verified": False,
            "verification_score": 0.0,
            "total_claims": len(claims),
            "supported_claims": 0,
            "partially_supported_claims": 0,
            "unsupported_claims": len(claims),
            "claims": claim_results,
        }

    # Strip bracketed citations from claims before computing embeddings & token overlap
    eval_claims = [re.sub(r"\[(?:Doc|Page|http)[^\]]*\]", "", c).strip() or c for c in claims]

    # Embeddings for claims and evidence
    try:
        embeddings = get_embeddings()
        claim_embeddings = np.array(embeddings.embed_documents(eval_claims))
        evidence_texts = [e.get("content", "")[:2500] for e in evidence_items]
        evidence_embeddings = np.array(embeddings.embed_documents(evidence_texts))

        norm_claims = np.linalg.norm(claim_embeddings, axis=1, keepdims=True)
        norm_evidence = np.linalg.norm(evidence_embeddings, axis=1, keepdims=True)
        norm_claims[norm_claims == 0] = 1e-9
        norm_evidence[norm_evidence == 0] = 1e-9

        claim_normed = claim_embeddings / norm_claims
        evidence_normed = evidence_embeddings / norm_evidence
        similarity_matrix = np.dot(claim_normed, evidence_normed.T)
    except Exception:
        similarity_matrix = None

    claim_results = []
    supported_cnt = 0
    partial_cnt = 0
    unsupported_cnt = 0

    for idx, claim in enumerate(claims):
        eval_text = eval_claims[idx]
        claim_tokens = set(re.findall(r"\w+", eval_text.lower()))

        # Compute lexical overlap against each evidence chunk
        best_ev_idx = 0
        best_lex_score = 0.0
        for ev_idx, ev in enumerate(evidence_items):
            ev_tokens = set(re.findall(r"\w+", ev.get("content", "").lower()))
            if ev_tokens and claim_tokens:
                overlap = len(claim_tokens & ev_tokens) / len(claim_tokens)
                if overlap > best_lex_score:
                    best_lex_score = overlap
                    if similarity_matrix is None:
                        best_ev_idx = ev_idx

        # Compute combined score
        if similarity_matrix is not None:
            best_ev_idx = int(np.argmax(similarity_matrix[idx]))
            dense_score = float(similarity_matrix[idx][best_ev_idx])
            best_score = max(dense_score, 0.60 * dense_score + 0.40 * best_lex_score, best_lex_score * 0.90)
        else:
            best_score = best_lex_score

        matched_ev = evidence_items[best_ev_idx] if evidence_items else {}
        matched_page = matched_ev.get("page", 1)
        if matched_page == 0:
            matched_page = 1

        # Check numerical grounding if claim contains quantitative figures
        claim_nums = _extract_numbers(eval_text)
        if claim_nums and matched_ev:
            ev_nums = _extract_numbers(matched_ev.get("content", ""))
            overlap_count = len(claim_nums & ev_nums)
            if overlap_count == 0:
                # Numerical hallucination: quantitative assertions completely absent from evidence
                best_score = min(best_score * 0.30, 0.25)
            elif overlap_count < len(claim_nums):
                ratio = overlap_count / len(claim_nums)
                best_score = best_score * (0.5 + 0.5 * ratio)

        if best_score >= 0.50:
            status = "supported"
            supported_cnt += 1
        elif best_score >= 0.30:
            status = "partially_supported"
            partial_cnt += 1
        else:
            status = "unsupported"
            unsupported_cnt += 1

        matched_passage = matched_ev.get("content", "")
        anchor = _extract_anchor_phrase(matched_passage, eval_text)
        offset = None
        if anchor and matched_passage:
            start_pos = matched_passage.find(anchor)
            if start_pos != -1:
                offset = {"start": start_pos, "end": start_pos + len(anchor)}

        claim_results.append({
            "claim_id": f"claim_{idx+1}",
            "claim": claim,
            "status": status,
            "confidence": round(float(best_score), 3),
            "source_document": matched_ev.get("document", "Unknown"),
            "source_page": matched_page,
            "source_excerpt": (matched_passage)[:150] + ("..." if len(matched_passage) > 150 else ""),
            "document_id": str(matched_ev.get("document_id")) if matched_ev.get("document_id") else None,
            "chunk_id": matched_ev.get("chunk_id"),
            "passage_text": matched_passage if matched_passage else None,
            "anchor_phrase": anchor if anchor else None,
            "char_offset": offset
        })

    total = len(claims)
    score = round(((supported_cnt + 0.5 * partial_cnt) / total) * 100, 1) if total > 0 else 100.0

    return {
        "verified": score >= 70.0,
        "verification_score": score,
        "total_claims": total,
        "supported_claims": supported_cnt,
        "partially_supported_claims": partial_cnt,
        "unsupported_claims": unsupported_cnt,
        "claims": claim_results
    }

