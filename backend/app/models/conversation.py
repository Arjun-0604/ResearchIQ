def conversation_response(conv: dict) -> dict:
    return {
        "id": str(conv["_id"]),
        "user_id": str(conv["user_id"]),
        "title": conv.get("title"),
        "created_at": conv.get("created_at"),
        "updated_at": conv.get("updated_at")
    }

def message_response(msg: dict) -> dict:
    return {
        "id": str(msg["_id"]),
        "conversation_id": str(msg["conversation_id"]),
        "role": msg.get("role"),
        "content": msg.get("content"),
        "sources": msg.get("sources", []),
        "created_at": msg.get("created_at")
    }
