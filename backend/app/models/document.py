def document_response(doc: dict) -> dict:
    return {
        "id": str(doc.get("_id") or doc.get("id", "")),
        "user_id": str(doc.get("user_id", "")),
        "filename": doc.get("filename"),
        "original_filename": doc.get("original_filename"),
        "file_size": doc.get("file_size"),
        "page_count": doc.get("page_count"),
        "status": doc.get("status"),
        "summary": doc.get("summary", None),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at")
    }
