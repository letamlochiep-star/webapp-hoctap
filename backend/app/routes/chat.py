from fastapi import APIRouter
from ..schemas import ChatRequest, ChatResponse
from ..services.ai_tutor import reply_chat

router = APIRouter(prefix="/api", tags=["Chat"])

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    """
    API hội thoại với Gia sư AI theo phương pháp Socratic
    """
    return reply_chat(message=req.message, mode=req.mode, context=req.context)
