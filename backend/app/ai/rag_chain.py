import json
import random
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from app.ai.llm import get_llm
from app.ai.retriever import search, get_vectorstore
from app.ai.prompts import QA_PROMPT, CHUNK_SUMMARY_PROMPT, FINAL_SUMMARY_PROMPT, COMPARISON_PROMPT
from app.database.mongodb import get_database

async def ask_question(user_id: str, question: str, document_ids: list[str] | None = None, conversation_history: list[dict] | None = None) -> dict:
    llm = get_llm()
    chunks = search(user_id, question, k=5, document_ids=document_ids)

    context_parts = []
    sources = []
    unique_sources = set()

    db = get_database()

    for chunk in chunks:
        doc_id = chunk.metadata.get("document_id")
        page = chunk.metadata.get("page", 1)
        chunk_idx = chunk.metadata.get("chunk_index", 0)

        context_parts.append(f"--- Document: {doc_id} | Page: {page} ---\n{chunk.page_content}")

        source_key = f"{doc_id}_{page}"
        if source_key not in unique_sources:
            unique_sources.add(source_key)
            try:
                from bson import ObjectId
                query_id = ObjectId(doc_id) if isinstance(doc_id, str) and ObjectId.is_valid(doc_id) else (doc_id if isinstance(doc_id, ObjectId) else None)
                doc_record = await db.documents.find_one({"_id": query_id})
            except Exception:
                doc_record = None
            filename = doc_record.get("original_filename", "Unknown") if doc_record else "Unknown"
            sources.append({
                "document": filename,
                "page": page,
                "chunk_id": chunk_idx,
                "document_id": doc_id
            })

    context = "\n\n".join(context_parts)
    system_content = QA_PROMPT.format(context=context, question=question)

    messages = [SystemMessage(content=system_content)]

    if conversation_history:
        for msg in conversation_history:
            if msg.get("role") == "user":
                messages.append(HumanMessage(content=msg.get("content", "")))
            elif msg.get("role") == "assistant":
                messages.append(AIMessage(content=msg.get("content", "")))

    messages.append(HumanMessage(content=question))

    response = await llm.ainvoke(messages)

    return {
        "answer": response.content,
        "sources": sources
    }

async def summarize_document(user_id: str, document_id: str) -> dict:
    llm = get_llm()
    vectorstore = get_vectorstore(user_id)
    collection = vectorstore._collection
    results = collection.get(where={"document_id": document_id})
    chunks = results.get("documents", [])

    if not chunks:
        return {}

    batch_size = 5
    batches = [chunks[i:i + batch_size] for i in range(0, len(chunks), batch_size)]
    batch_summaries = []

    for batch in batches:
        batch_text = "\n\n".join(batch)
        prompt = CHUNK_SUMMARY_PROMPT.format(text=batch_text)
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        batch_summaries.append(res.content)

    combined_summaries = "\n\n".join(batch_summaries)
    final_prompt = FINAL_SUMMARY_PROMPT.format(summaries=combined_summaries)

    final_res = await llm.ainvoke([HumanMessage(content=final_prompt)])

    try:
        content = final_res.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        return json.loads(content)
    except Exception:
        return {}

async def compare_documents(user_id: str, document_ids: list[str]) -> dict:
    llm = get_llm()
    vectorstore = get_vectorstore(user_id)
    collection = vectorstore._collection

    docs_context_parts = []
    for doc_id in document_ids:
        results = collection.get(where={"document_id": doc_id})
        chunks = results.get("documents", [])
        if chunks:
            sample_size = min(10, len(chunks))
            sampled_chunks = chunks[:3] + random.sample(chunks[3:], max(0, sample_size - 3)) if len(chunks) > 3 else chunks
            docs_context_parts.append(f"--- Document ID: {doc_id} ---\n" + "\n\n".join(sampled_chunks))

    documents_context = "\n\n".join(docs_context_parts)
    prompt = COMPARISON_PROMPT.format(documents_context=documents_context)

    res = await llm.ainvoke([HumanMessage(content=prompt)])

    try:
        content = res.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        return json.loads(content)
    except Exception:
        return {}
