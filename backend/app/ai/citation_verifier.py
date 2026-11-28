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


def verify_comparison_claims(
    claims: list[str] | list[dict[str, Any]],
    evidence_items: list[dict[str, Any]],
    compared_doc_ids: list[str] | None = None
) -> list[dict[str, Any]]:
    """
    Multi-document citation verification and evidence provenance engine.
    Verifies comparative statements and analytical findings against the compiled
    multi-document evidence pool, enforcing strict document/tenant isolation boundaries,
    independent numerical checking, anchor phrase extraction, and multi-source attribution.
    """
    if not claims:
        return []

    # 1. Normalize claim inputs
    raw_claims: list[str] = []
    for c in claims:
        if isinstance(c, str):
            c_str = c.strip()
            if c_str:
                raw_claims.append(c_str)
        elif isinstance(c, dict):
            t = c.get("text") or c.get("claim") or ""
            if isinstance(t, str) and t.strip():
                raw_claims.append(t.strip())

    if not raw_claims:
        return []

    # 2. Enforce strict document isolation: only evaluate evidence from allowed comparison document IDs
    allowed_ids = set(str(d) for d in compared_doc_ids) if compared_doc_ids else None
    valid_evidence = []
    for ev in (evidence_items or []):
        if not isinstance(ev, dict):
            continue
        doc_id = str(ev.get("document_id") or "")
        content = str(ev.get("content") or "").strip()
        if not content:
            continue
        if allowed_ids is not None and doc_id not in allowed_ids:
            continue
        valid_evidence.append(ev)

    # 3. Strip bracketed citations from claim text for objective semantic scoring
    eval_claims = [re.sub(r"\[(?:Doc|Page|http)[^\]]*\]", "", c).strip() or c for c in raw_claims]

    # Handle case with zero valid evidence
    if not valid_evidence:
        verified_empty = []
        for c_text in raw_claims:
            nums = _extract_numbers(c_text)
            verified_empty.append({
                "text": c_text,
                "verification_status": "unsupported",
                "claim_type": "reported_result" if nums else "comparative_analysis",
                "numerical_status": "unverified" if nums else "not_applicable",
                "citations": [],
                "explanation": "No indexed evidence available for verification."
            })
        return verified_empty

    # 4. Dense embedding representations
    similarity_matrix = None
    try:
        embeddings = get_embeddings()
        claim_embeddings = np.array(embeddings.embed_documents(eval_claims))
        evidence_texts = [str(e.get("content", ""))[:2500] for e in valid_evidence]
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

    # Group evidence items by document_id for multi-source attribution
    evidence_by_doc: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    all_ev_nums = set().union(*(_extract_numbers(str(e.get("content", ""))) for e in valid_evidence))

    for ev_idx, ev in enumerate(valid_evidence):
        did = str(ev.get("document_id") or "unknown")
        if did not in evidence_by_doc:
            evidence_by_doc[did] = []
        evidence_by_doc[did].append((ev_idx, ev))

    verified_results: list[dict[str, Any]] = []

    # 5. Evaluate each claim against multi-document evidence
    for idx, claim_text in enumerate(raw_claims):
        eval_text = eval_claims[idx]
        claim_tokens = set(re.findall(r"\w+", eval_text.lower()))
        claim_nums = _extract_numbers(eval_text)

        # Determine numerical status
        if not claim_nums:
            num_status = "not_applicable"
        elif claim_nums.issubset(all_ev_nums):
            num_status = "verified"
        else:
            num_status = "unverified"

        matched_citations: list[dict[str, Any]] = []

        # Find best supporting passage per compared document
        for did, doc_ev_list in evidence_by_doc.items():
            best_doc_ev = None
            best_doc_score = 0.0

            for ev_idx, ev in doc_ev_list:
                ev_content = str(ev.get("content", ""))
                ev_tokens = set(re.findall(r"\w+", ev_content.lower()))
                lex_score = len(claim_tokens & ev_tokens) / len(claim_tokens) if (claim_tokens and ev_tokens) else 0.0

                if similarity_matrix is not None:
                    dense_score = float(similarity_matrix[idx][ev_idx])
                    combined_score = max(dense_score, 0.60 * dense_score + 0.40 * lex_score, lex_score * 0.90)
                else:
                    combined_score = lex_score

                # Numerical consistency check
                if claim_nums:
                    ev_nums = _extract_numbers(ev_content)
                    overlap_count = len(claim_nums & ev_nums)
                    if overlap_count == 0:
                        # Chunk does not contain any of the claim's asserted numbers
                        combined_score = min(combined_score * 0.30, 0.25)
                    else:
                        # Chunk contains numbers from the claim; check overall grounding
                        if not claim_nums.issubset(all_ev_nums):
                            ratio = len(claim_nums & all_ev_nums) / len(claim_nums)
                            combined_score = combined_score * (0.5 + 0.5 * ratio)

                if combined_score > best_doc_score:
                    best_doc_score = combined_score
                    best_doc_ev = ev

            # If document has evidence with meaningful support (>= 0.30)
            if best_doc_ev is not None and best_doc_score >= 0.30:
                passage = str(best_doc_ev.get("content", ""))
                anchor = _extract_anchor_phrase(passage, eval_text)
                offset = None
                if anchor and passage:
                    start_pos = passage.find(anchor)
                    if start_pos != -1:
                        offset = {"start": start_pos, "end": start_pos + len(anchor)}

                p = best_doc_ev.get("page", 1)
                valid_page = int(p) if (isinstance(p, (int, str)) and str(p).isdigit() and int(p) > 0) else 1

                c_status = "supported" if (best_doc_score >= 0.50 and num_status != "unverified") else "partially_supported"

                matched_citations.append({
                    "document_id": str(best_doc_ev.get("document_id")),
                    "document_name": str(best_doc_ev.get("document_name") or best_doc_ev.get("document") or "Document"),
                    "page": valid_page,
                    "chunk_id": str(best_doc_ev.get("chunk_id") or f"{best_doc_ev.get('document_id')}_{best_doc_ev.get('chunk_index', 0)}"),
                    "evidence_excerpt": (passage[:180] + "...") if len(passage) > 180 else passage,
                    "passage_text": passage,
                    "anchor_phrase": anchor if anchor else None,
                    "char_offset": offset,
                    "confidence": round(float(best_doc_score), 3),
                    "status": c_status
                })

        # Sort citations descending by confidence
        matched_citations.sort(key=lambda c: c["confidence"], reverse=True)

        # Derive claim status
        if any(c["status"] == "supported" for c in matched_citations) and num_status != "unverified":
            claim_status = "supported"
            explanation = "Directly supported by source evidence."
        elif matched_citations or (num_status == "unverified" and any(c["confidence"] >= 0.30 for c in matched_citations)):
            claim_status = "partially_supported"
            if num_status == "unverified":
                explanation = "Partially supported, but contains unverified quantitative metrics."
            else:
                explanation = "Partially supported with reasonable comparative inference."
        else:
            claim_status = "unsupported"
            explanation = "Supplied research evidence does not adequately support this claim."

        # Do not attach fabricated citations to unsupported claims
        active_citations = matched_citations if claim_status != "unsupported" else []

        verified_results.append({
            "text": claim_text,
            "verification_status": claim_status,
            "claim_type": "reported_result" if claim_nums else "comparative_analysis",
            "numerical_status": num_status,
            "citations": active_citations,
            "explanation": explanation
        })

    return verified_results

