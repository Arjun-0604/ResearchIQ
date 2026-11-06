def user_response(user: dict) -> dict:
    return {
        "id": str(user.get("_id") or user.get("id", "")),
        "name": user.get("name"),
        "email": user.get("email"),
        "created_at": user.get("created_at")
    }
