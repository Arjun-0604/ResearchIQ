def conversation_response(conv: dict) -> dict:
    return {
        "id": str(conv.get("_id") or conv.get("id", "")),
        "user_id": str(conv.get("user_id", "")),
        "title": conv.get("title"),
        "created_at": conv.get("created_at"),
        "updated_at": conv.get("updated_at")
    }

def message_response(msg: dict) -> dict:
    return {
        "id": str(msg.get("_id") or msg.get("id", "")),
        "conversation_id": str(msg.get("conversation_id", "")),
        "role": msg.get("role"),
        "content": msg.get("content"),
        "sources": msg.get("sources", []),
        "created_at": msg.get("created_at")
    }
