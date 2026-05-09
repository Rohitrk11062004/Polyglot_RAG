from fastapi import APIRouter, HTTPException

from src.api.deps import conversation_store
from src.api.schemas.chat import AddMessageRequest, ConversationResponse, CreateConversationRequest, CreateConversationResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/conversations", response_model=CreateConversationResponse)
def create_conversation(payload: CreateConversationRequest) -> CreateConversationResponse:
    cid = conversation_store.create_conversation(payload.title)
    return CreateConversationResponse(conversation_id=cid, title=payload.title)


@router.get("/conversations")
def list_conversations() -> dict:
    return {"conversations": conversation_store.list_conversations()}


@router.post("/conversations/{conversation_id}/messages")
def add_message(conversation_id: str, payload: AddMessageRequest) -> dict:
    if not conversation_store.get_messages(conversation_id, limit=1) and conversation_id not in {
        c["conversation_id"] for c in conversation_store.list_conversations(limit=1000)
    }:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conversation_store.add_message(conversation_id, payload.role, payload.content)
    return {"ok": True}


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation(conversation_id: str) -> ConversationResponse:
    messages = conversation_store.get_messages(conversation_id)
    if not messages and conversation_id not in {c["conversation_id"] for c in conversation_store.list_conversations(limit=1000)}:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationResponse(conversation_id=conversation_id, messages=messages)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str) -> dict:
    conversation_store.delete_conversation(conversation_id)
    return {"ok": True}

