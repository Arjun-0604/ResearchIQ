from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
from app.utils.dependencies import get_current_user
from app.schemas.chat import ChatRequest, RenameConversationRequest
from app.database.mongodb import get_database
from app.models.conversation import conversation_response, message_response
from app.ai import rag_chain
from app.utils.validation import validate_object_id

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/")
async def chat(request: ChatRequest, user: dict = Depends(get_current_user)):
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    user_id = str(user_oid)
    now = datetime.now(timezone.utc)

    conversation_id = request.conversation_id
    if not conversation_id:
        title = request.message[:50]
        conv = {
            "user_id": user_oid,
            "title": title,
            "created_at": now,
            "updated_at": now
        }
        res = await db.conversations.insert_one(conv)
        conv_oid = res.inserted_id
        conversation_id = str(conv_oid)
    else:
        conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
        conv = await db.conversations.find_one({"_id": conv_oid})
        if not conv or str(conv["user_id"]) != user_id:
            raise HTTPException(status_code=403, detail="Forbidden")

    cursor = db.messages.find({"conversation_id": conv_oid}).sort("created_at", -1).limit(10)
    recent_msgs = await cursor.to_list(length=10)
    recent_msgs.reverse()

    history = [{"role": m["role"], "content": m["content"]} for m in recent_msgs]

    answer_data = await rag_chain.ask_question(user_id, request.message, request.document_ids or [], history)
    answer = answer_data.get("answer", "")
    sources = answer_data.get("sources", [])

    user_msg = {
        "conversation_id": conv_oid,
        "role": "user",
        "content": request.message,
        "created_at": datetime.now(timezone.utc)
    }
    await db.messages.insert_one(user_msg)

    asst_msg = {
        "conversation_id": conv_oid,
        "role": "assistant",
        "content": answer,
        "sources": sources,
        "created_at": datetime.now(timezone.utc)
    }
    await db.messages.insert_one(asst_msg)

    await db.conversations.update_one(
        {"_id": conv_oid},
        {"$set": {"updated_at": datetime.now(timezone.utc)}}
    )

    return {
        "answer": answer,
        "sources": sources,
        "conversation_id": conversation_id
    }


@router.get("/conversations")
async def get_conversations(user: dict = Depends(get_current_user)):
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    cursor = db.conversations.find({"user_id": user_oid}).sort("updated_at", -1)
    convs = await cursor.to_list(length=None)
    return [conversation_response(c) for c in convs]


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
    conv = await db.conversations.find_one({"_id": conv_oid})
    if not conv or str(conv["user_id"]) != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    cursor = db.messages.find({"conversation_id": conv_oid}).sort("created_at", 1)
    msgs = await cursor.to_list(length=None)

    res = conversation_response(conv)
    res["messages"] = [message_response(m) for m in msgs]
    return res


@router.put("/conversations/{conversation_id}")
async def rename_conversation(conversation_id: str, request: RenameConversationRequest, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
    conv = await db.conversations.find_one({"_id": conv_oid})
    if not conv or str(conv["user_id"]) != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.conversations.update_one(
        {"_id": conv_oid},
        {"$set": {"title": request.title, "updated_at": datetime.now(timezone.utc)}}
    )
    return {"success": True}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
    conv = await db.conversations.find_one({"_id": conv_oid})
    if not conv or str(conv["user_id"]) != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.messages.delete_many({"conversation_id": conv_oid})
    await db.conversations.delete_one({"_id": conv_oid})
    return {"success": True}
