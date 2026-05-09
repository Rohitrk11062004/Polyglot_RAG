from pydantic import BaseModel, Field


class CreateConversationRequest(BaseModel):
    title: str = "New Chat"


class CreateConversationResponse(BaseModel):
    conversation_id: str
    title: str


class AddMessageRequest(BaseModel):
    role: str = Field(pattern="^(user|assistant|system)$")
    content: str = Field(min_length=1)


class ConversationResponse(BaseModel):
    conversation_id: str
    messages: list[dict]

