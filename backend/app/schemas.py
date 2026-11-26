from typing import Optional, Literal
from pydantic import BaseModel, Field

class GradingResponse(BaseModel):
    """
    JSON Schema chuẩn đầu ra của hệ thống Gia Sư Chấm Bài Qua Ảnh
    Tuân thủ đúng 9 trường bắt buộc theo đặc tả yêu cầu và Rules/AGENTS.md
    """
    status: Literal["correct", "error", "need_retake"] = Field(
        ...,
        description="Trạng thái bài làm: 'correct' (làm đúng 100%), 'error' (có bước sai), 'need_retake' (ảnh mờ/thiếu đề)"
    )
    ocr_summary: str = Field(
        ...,
        description="Tóm tắt đề bài và các bước giải đọc được từ ảnh (định dạng KaTeX)"
    )
    good_points: str = Field(
        ...,
        description="Điểm học sinh đã làm tốt (khen ngợi trước khi chỉ ra lỗi sai)"
    )
    first_error_step: str = Field(
        ...,
        description="Trích nguyên văn bước giải bị sai đầu tiên (hoặc 'Không có lỗi sai' nếu đúng 100%)"
    )
    error_reason: str = Field(
        ...,
        description="Giải thích ngắn gọn nguyên nhân vì sao bước đó sai"
    )
    hint_level_1: str = Field(
        ...,
        description="Gợi ý Cấp 1 (nhắc lại quy tắc, điều kiện xác định, không lộ đáp án)"
    )
    hint_level_2: str = Field(
        ...,
        description="Gợi ý Cấp 2 (hướng dẫn cụ thể bước biến đổi tiếp theo)"
    )
    full_solution: str = Field(
        ...,
        description="Lời giải chuẩn chi tiết từng bước (hiện ngay khi ở chế độ Chấm nhanh)"
    )
    similar_exercise: str = Field(
        ...,
        description="01 bài tập tương tự cùng dạng toán để học sinh tự luyện lại"
    )

class Base64GradingRequest(BaseModel):
    """Payload JSON khi client gửi ảnh dạng base64"""
    image_base64: str = Field(..., description="Dữ liệu ảnh base64 (có thể có hoặc không có prefix data:image/...)")
    file_name: Optional[str] = Field("bai_lam.png", description="Tên tệp ảnh")
    note: Optional[str] = Field("", description="Ghi chú thêm của học sinh")
    mode: Literal["tutor", "fast"] = Field("tutor", description="Chế độ: 'tutor' (Gia sư) hoặc 'fast' (Chấm nhanh)")

class ChatRequest(BaseModel):
    message: str = Field(..., description="Câu hỏi hoặc lời giải sửa lại của học sinh")
    mode: Literal["tutor", "fast"] = Field("tutor", description="Chế độ đang chọn")
    context: Optional[dict] = Field(None, description="Ngữ cảnh bài đang chấm")

class ChatResponse(BaseModel):
    reply: str = Field(..., description="Câu trả lời của Gia sư AI (định dạng KaTeX)")
    suggested_actions: list[str] = Field(default_factory=list, description="Các gợi ý thao tác nhanh tiếp theo")
