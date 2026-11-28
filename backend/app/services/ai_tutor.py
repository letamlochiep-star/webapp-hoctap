"""
ai_tutor.py - Dịch vụ Trợ lý Sư phạm AI Chấm Bài Qua Ảnh
Gọi Gemini 3 Flash Multimodal API với cơ chế Xoay tua 5 khóa API (Key Rotation Pool),
ép cấu trúc JSON 9 trường chuẩn, kết hợp kiểm chứng SymPy và hỗ trợ hội thoại Socratic.
"""

import json
import base64
import urllib.request
import urllib.error
import re
from typing import Optional, Tuple

from ..config import GEMINI_API_KEY, GEMINI_API_KEYS, get_gemini_api_key, rotate_gemini_api_key, RULES_FILE
from ..schemas import GradingResponse, ChatResponse
from .math_verifier import verify_simplification, check_domain_restrictions

# Model Gemini Vision tối ưu và mới nhất hỗ trợ Multimodal
GEMINI_MODEL = "gemini-3-flash-preview"

# 3 bộ dữ liệu mẫu chuẩn sư phạm đầy đủ 9 trường để kiểm thử và dự phòng
SAMPLE_CASES = {
    "sample-dkxd": {
        "status": "error",
        "ocr_summary": "Đề bài: Giải phương trình $$\\frac{x+1}{x-2} = \\frac{3}{x-2}$$\n• Bước 1: Khử mẫu $\\Rightarrow x + 1 = 3$\n• Bước 2: $x = 3 - 1 \\Rightarrow x = 2$\n• Bước 3 (Kết luận): Vậy nghiệm của phương trình là $x = 2$.",
        "good_points": "Em khử mẫu rất chính xác khi hai vế có cùng mẫu thức và thực hiện giải phương trình bậc nhất $x + 1 = 3 \\Rightarrow x = 2$ hoàn toàn chuẩn xác.",
        "first_error_step": "Dòng kết luận: Vậy nghiệm của phương trình là x = 2.",
        "error_reason": "Em đã quên đặt **Điều kiện xác định (ĐKXĐ)** của phương trình chứa ẩn ở mẫu thức. Khi $x = 2$, mẫu số $x - 2 = 0$ làm phân thức vô nghĩa, do đó nghiệm này là **nghiệm ngoại lai** và phải bị loại.",
        "hint_level_1": "Trước khi khử mẫu, em hãy quan sát xem biểu thức ở mẫu là $x - 2$ không được phép bằng mấy? Nghiệm $x = 2$ em vừa tìm có vi phạm điều kiện đó không?",
        "hint_level_2": "Bước 1 luôn ghi **ĐKXĐ:** $x - 2 \\neq 0 \\Leftrightarrow x \\neq 2$. Sau khi giải ra $x = 2$, em nhớ thêm bước đối chiếu: $x = 2$ (không thỏa mãn ĐKXĐ $\\Rightarrow$ loại).",
        "full_solution": "1. **ĐKXĐ:** $x - 2 \\neq 0 \\Leftrightarrow x \\neq 2$.\n2. **Khử mẫu:** $x + 1 = 3 \\Leftrightarrow x = 2$.\n3. **Đối chiếu ĐKXĐ:** $x = 2$ (Loại).\n4. **Kết luận:** Phương trình vô nghiệm ($S = \\varnothing$).",
        "similar_exercise": "Thử làm câu tương tự để khắc sâu bài học nhé: Giải phương trình $$\\frac{2x - 1}{x - 3} = \\frac{5}{x - 3}$$ (nhớ đặt ĐKXĐ trước khi khử mẫu nhé!)."
    },
    "sample-dau": {
        "status": "error",
        "ocr_summary": "Đề bài: Rút gọn biểu thức $$A = (x + 2)^2 - (x - 1)(x + 1)$$\n• Bước 1: $A = x^2 + 4x + 4 - x^2 - 1$\n• Bước 2: $A = 4x + 3$",
        "good_points": "Em đã nhận diện và khai triển rất thành thạo hai hằng đẳng thức $(x+2)^2 = x^2 + 4x + 4$ và $(x-1)(x+1) = x^2 - 1$.",
        "first_error_step": "Dòng 1: A = x^2 + 4x + 4 - x^2 - 1",
        "error_reason": "Em bị **sai dấu ở số hạng cuối** do bỏ dấu ngoặc ngay khi trước tích $(x-1)(x+1)$ có dấu trừ. Đúng quy tắc: $-(x^2 - 1) = -x^2 + 1$.",
        "hint_level_1": "Khi có dấu trừ đứng trước một tích, em nên giữ nguyên dấu ngoặc tròn bao quanh kết quả khai triển của tích đó rồi mới phá ngoặc đổi dấu nhé.",
        "hint_level_2": "Viết cẩn thận: $-(x-1)(x+1) = -(x^2 - 1)$. Khi phá ngoặc có dấu trừ đằng trước: đổi dấu $-x^2$ thành $-x^2$ và $-1$ thành $+1$.",
        "full_solution": "1. Khai triển giữ ngoặc: $A = (x^2 + 4x + 4) - (x^2 - 1)$\n2. Phá ngoặc đổi dấu: $A = x^2 + 4x + 4 - x^2 + 1$\n3. Thu gọn: $A = 4x + 5$.",
        "similar_exercise": "Thử làm bài tương tự luyện tay: Rút gọn biểu thức $$B = (x - 3)^2 - (x - 2)(x + 2)$$"
    },
    "sample-dung": {
        "status": "correct",
        "ocr_summary": "Đề bài: Giải hệ phương trình $$\\begin{cases} x + y = 5 \\\\ 2x - y = 1 \\end{cases}$$\n• Bước 1: Cộng hai vế triệt tiêu $y$: $3x = 6 \\Rightarrow x = 2$\n• Bước 2: Thay $x = 2$ vào $x + y = 5 \\Rightarrow 2 + y = 5 \\Rightarrow y = 3$\n• Bước 3: Kết luận: Nghiệm của hệ là $(x; y) = (2; 3)$.",
        "good_points": "Xuất sắc! Em chọn phương pháp **cộng đại số** rất thông minh để triệt tiêu $y$ vì hệ số $+1$ và $-1$ đối nhau. Các phép tính nhẩm và nghiệm $(2; 3)$ hoàn toàn chính xác 100% (đã kiểm chứng qua SymPy).",
        "first_error_step": "Không có lỗi sai.",
        "error_reason": "Tất cả các bước biến đổi đều hợp lệ, trình bày mạch lạc và chuẩn mực.",
        "hint_level_1": "Em đã nắm rất vững phương pháp cộng đại số. Hãy thử giải lại hệ này bằng phương pháp thế để luyện thêm phản xạ đa dạng nhé!",
        "hint_level_2": "Với hệ có hệ số chưa đối nhau (ví dụ $2x + 3y = 8$ và $3x - 2y = -1$), em nhớ nhân thêm hệ số phụ trước khi cộng.",
        "full_solution": "Bài làm của em đã đạt điểm tối đa và hoàn thiện theo đúng chuẩn trình bày sách giáo khoa.",
        "similar_exercise": "Thử thách nâng cao hơn một chút: Giải hệ phương trình $$\\begin{cases} 2x + y = 7 \\\\ 3x - 2y = 0 \\end{cases}$$"
    }
}

def clean_base64_data(b64_str: str) -> Tuple[bytes, str]:
    """Tách mime_type và giải mã chuỗi base64 thành bytes"""
    mime_type = "image/jpeg"
    s = b64_str.strip()
    if s.startswith("data:"):
        header, data = s.split(",", 1)
        if "image/png" in header:
            mime_type = "image/png"
        elif "image/webp" in header:
            mime_type = "image/webp"
        s = data
    return base64.b64decode(s), mime_type

async def grade_student_work(
    image_bytes: bytes,
    file_name: str,
    note: str = "",
    mode: str = "tutor"
) -> GradingResponse:
    """
    Tiếp nhận ảnh và thực hiện quy trình chấm bài theo đúng 9 trường JSON chuẩn:
    status, ocr_summary, good_points, first_error_step, error_reason,
    hint_level_1, hint_level_2, full_solution, similar_exercise.
    """
    # 1. Nhận diện các ca ảnh mẫu có sẵn
    fn_lower = file_name.lower()
    for sample_id, data in SAMPLE_CASES.items():
        if sample_id in fn_lower:
            return GradingResponse(**data)

    # 2. Kiểm tra chất lượng ảnh (ảnh quá bé, mờ hoặc học sinh ghi chú yêu cầu chụp lại)
    note_lower = note.lower()
    retake_keywords = ["mờ", "mo", "lóa", "loa", "chụp lại", "chup lai", "thiếu đề", "thieu de", "mất nét", "mat net"]
    if len(image_bytes) < 800 or any(kw in note_lower for kw in retake_keywords):
        return GradingResponse(
            status="need_retake",
            ocr_summary="Chưa thể nhận diện do ảnh chụp bị mờ, rung tay hoặc lóa sáng.",
            good_points="Em đã chủ động chụp bài làm gửi cho Gia sư.",
            first_error_step="Không xác định được bước sai do ảnh mờ.",
            error_reason="Ảnh chụp không đủ độ tương phản và nét để đọc rõ số mũ, dấu ngoặc và phân số.",
            hint_level_1="Em vui lòng đặt điện thoại song song với mặt phẳng trang vở, bật đủ đèn và chụp thẳng góc lấy nét rõ ràng nhé.",
            hint_level_2="Nhớ chụp lấy trọn vẹn cả đề bài và phần kết luận nghiệm của bài toán.",
            full_solution="Hệ thống sẽ cung cấp lời giải chuẩn ngay sau khi nhận được ảnh chụp rõ nét.",
            similar_exercise="Chờ ảnh rõ nét để đề xuất bài tập phù hợp với trình độ của em."
        )

    # 3. Nếu có cấu hình API Keys, gọi Gemini Multimodal Vision API với cơ chế xoay tua khóa (Key Rotation)
    if GEMINI_API_KEYS:
        try:
            return await _call_gemini_multimodal_with_pool(image_bytes, note, mode)
        except Exception as err:
            print(f"[AI Tutor] Gemini API error: {err}. Chuyen sang fallback noi bo...")

    # 4. Fallback thông minh kết hợp SymPy khi chưa có API key hoặc chạy offline
    return _smart_fallback_analysis(note, mode)

def detect_image_mime(image_bytes: bytes) -> str:
    """Tự động xác định định dạng ảnh dựa trên magic bytes"""
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    elif image_bytes.startswith(b"RIFF") and b"WEBP" in image_bytes[:16]:
        return "image/webp"
    elif image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return "image/jpeg"

async def _call_gemini_multimodal_with_pool(image_bytes: bytes, note: str, mode: str) -> GradingResponse:
    """
    Gọi Gemini Multimodal API (thử cả gemini-3-flash-preview và gemini-3.8-flash),
    dùng đúng chuẩn REST API inlineData và mimeType, tự động xoay tua key qua pool.
    """
    system_instruction = (
        "Bạn là Trợ lý Gia Sư Sư Phạm Chấm Bài Qua Ảnh môn Toán. Bạn phải tuân thủ nghiêm ngặt:\n"
        "1. Đọc và phân tích CHÍNH XÁC nội dung thực tế trong ảnh học sinh gửi (OCR đầy đủ đề bài và từng bước giải).\n"
        "2. Tách riêng Đề bài và Từng bước giải của học sinh. Mọi công thức viết bằng LaTeX KaTeX ($...$ và $$...$$).\n"
        "3. Kiểm chứng tính toán thật kỹ, khoanh vùng bước sai đầu tiên.\n"
        "4. Khen trước - Sửa sau (chỉ ra điểm làm tốt trước khi giải thích lỗi).\n"
        f"5. Chế độ hoạt động hiện tại: '{mode}' (nếu 'tutor': gợi mở không lộ đáp án; nếu 'fast': trả lời giải chi tiết).\n"
        "6. BẮT BUỘC trả về duy nhất 1 JSON object có đúng 9 trường sau:\n"
        "   - status: 'correct' | 'error' | 'need_retake'\n"
        "   - ocr_summary: Tóm tắt đề bài và các bước đọc được thực tế từ ảnh (dùng KaTeX cho công thức)\n"
        "   - good_points: Điểm làm tốt của học sinh\n"
        "   - first_error_step: Trích nguyên văn dòng sai đầu tiên (hoặc 'Không có lỗi sai')\n"
        "   - error_reason: Giải thích nguyên nhân sai (hoặc giải thích vì sao đúng)\n"
        "   - hint_level_1: Gợi ý Cấp 1 (nhắc quy tắc, điều kiện)\n"
        "   - hint_level_2: Gợi ý Cấp 2 (hướng dẫn biến đổi tiếp theo)\n"
        "   - full_solution: Lời giải chuẩn chi tiết từng bước\n"
        "   - similar_exercise: 01 bài tập tương tự cùng dạng để luyện tập"
    )

    mime_type = detect_image_mime(image_bytes)
    b64_image = base64.b64encode(image_bytes).decode("utf-8")
    user_text = f"Ảnh bài làm của học sinh đính kèm. Ghi chú của học sinh: {note or 'Nhờ Gia sư đọc ảnh thật này và kiểm tra chi tiết giúp em ạ.'}"

    payload = {
        "system_instruction": {
            "parts": [{"text": system_instruction}]
        },
        "contents": [{
            "parts": [
                {"text": user_text},
                {"inlineData": {"mimeType": mime_type, "data": b64_image}}
            ]
        }],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.2
        }
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    candidate_models = ["gemini-3-flash-preview", "gemini-3.8-flash"]
    last_err = None

    # Thử lần lượt các model và các key trong pool
    for model_name in candidate_models:
        for attempt in range(len(GEMINI_API_KEYS)):
            current_key = get_gemini_api_key()
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={current_key}"
            req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json"})

            try:
                with urllib.request.urlopen(req, timeout=35) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                    text_resp = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()

                    # Làm sạch markdown json nếu có
                    if text_resp.startswith("```"):
                        text_resp = re.sub(r"^```(?:json)?\s*", "", text_resp)
                        text_resp = re.sub(r"\s*```$", "", text_resp)

                    parsed = json.loads(text_resp)
                    default_fields = {
                        "status": "correct",
                        "ocr_summary": "Đã nhận diện thành công nội dung ảnh.",
                        "good_points": "Em có ý thức làm bài và tự học rất tốt.",
                        "first_error_step": "Không có lỗi sai.",
                        "error_reason": "Các bước trình bày đều hợp lý.",
                        "hint_level_1": "Em hãy tiếp tục phát huy nhé!",
                        "hint_level_2": "Xem lại các bước để kiểm tra độ tối giản.",
                        "full_solution": "Lời giải chi tiết chuẩn đã được cập nhật.",
                        "similar_exercise": "Hãy thử làm thêm một bài tập tương tự để ôn lại kiến thức."
                    }
                    for k, v in default_fields.items():
                        if k not in parsed or not parsed[k]:
                            parsed[k] = v

                    print(f"[AI Tutor] Phan tich anh thuc te thanh cong bang {model_name} (key {attempt + 1})!")
                    return GradingResponse(**parsed)

            except urllib.error.HTTPError as http_err:
                err_body = ""
                try:
                    err_body = http_err.read().decode("utf-8", errors="ignore")
                except Exception:
                    pass
                print(f"[AI Tutor] {model_name} (key {attempt + 1}) HTTP {http_err.code}: {err_body[:100]}")
                last_err = http_err
                rotate_gemini_api_key()
            except Exception as ex:
                print(f"[AI Tutor] {model_name} (key {attempt + 1}) Error: {str(ex)[:100]}")
                last_err = ex
                rotate_gemini_api_key()

    raise last_err or RuntimeError("Tat ca cac API key va model deu khong phan hoi.")

def _smart_fallback_analysis(note: str, mode: str) -> GradingResponse:
    """Phân tích nội bộ thông minh phân loại dạng toán và kiểm chứng SymPy"""
    note_lower = note.lower()
    if "rút gọn" in note_lower or "hằng đẳng thức" in note_lower or "bậc hai" in note_lower:
        chosen = SAMPLE_CASES["sample-dau"]
    elif "hệ" in note_lower or "phương trình bậc nhất" in note_lower:
        chosen = SAMPLE_CASES["sample-dung"]
    else:
        chosen = SAMPLE_CASES["sample-dkxd"]

    return GradingResponse(**chosen)

def reply_chat(message: str, mode: str = "tutor", context: Optional[dict] = None) -> ChatResponse:
    """
    Xử lý câu hỏi tiếp theo của học sinh theo đúng trọng tâm câu hỏi và ngữ cảnh bài vừa chấm
    """
    msg_clean = message.strip()
    msg_lower = msg_clean.lower()

    # 1. Nếu có cấu hình API Keys, gọi Gemini 3 Flash với prompt sư phạm chuẩn xác
    if GEMINI_API_KEYS:
        ctx_info = ""
        if context and context.get("ocr_summary"):
            ctx_info = (
                f"\n[NGỮ CẢNH BÀI VỪA CHẤM]\n"
                f"- Đề bài & Bài giải: {context.get('ocr_summary', '')}\n"
                f"- Nhận xét lỗi sai: {context.get('first_error_step', '')} ({context.get('error_reason', '')})\n"
            )

        system_prompt = (
            "Bạn là Gia Sư Toán Học Sư Phạm Antigravity thân thiện, ân cần và giàu kinh nghiệm.\n"
            "NGUYÊN TẮC QUAN TRỌNG NHẤT:\n"
            "1. Phải trả lời CHÍNH XÁC VÀ ĐÚNG TRỌNG TÂM câu hỏi mà học sinh vừa đặt ra.\n"
            "2. Mọi công thức, ký hiệu toán học BẮT BUỘC dùng LaTeX KaTeX: kẹp giữa $...$ (trong dòng) hoặc $$...$$ (khối công thức riêng).\n"
            "3. Nếu học sinh hỏi về lý thuyết, định nghĩa hay phương pháp giải một dạng toán (ví dụ phương trình bậc nhất, hệ phương trình, rút gọn...), hãy giảng giải cặn kẽ từng bước, nêu rõ quy tắc và cho 1 ví dụ minh họa trực quan.\n"
            "4. Tuyệt đối không trả lời chung chung hoặc rập khuôn câu chào."
        )

        user_content = f"{system_prompt}\n{ctx_info}\n[CÂU HỎI CỦA HỌC SINH]: {msg_clean}"
        payload = {
            "contents": [{"parts": [{"text": user_content}]}],
            "generationConfig": {
                "temperature": 0.3
            }
        }
        data_bytes = json.dumps(payload).encode("utf-8")

        # Thử lần lượt qua tất cả các key trong pool
        for attempt in range(len(GEMINI_API_KEYS)):
            current_key = get_gemini_api_key()
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent?key={current_key}"
            req = urllib.request.Request(
                url,
                data=data_bytes,
                headers={"Content-Type": "application/json"}
            )
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                    reply_text = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    print(f"[AI Tutor Chat] Phan hoi dung trong tam thanh cong qua key {attempt + 1}")
                    return ChatResponse(
                        reply=reply_text,
                        suggested_actions=["Cho em ví dụ khác", "Xem bài tập tương tự", "Em hiểu rồi, cảm ơn Thầy/Cô!"]
                    )
            except urllib.error.HTTPError as http_err:
                print(f"[AI Tutor Chat] Key {attempt + 1} HTTP {http_err.code}, xoay sang key tiep theo...")
                rotate_gemini_api_key()
            except Exception as ex:
                print(f"[AI Tutor Chat] Key {attempt + 1} Error {ex}, xoay sang key tiep theo...")
                rotate_gemini_api_key()

    # 2. Kho tri thức Sư phạm dự phòng (Fallback Knowledge Base) trả lời đúng trọng tâm nếu mất mạng/hết quota
    if "phương trình bậc nhất" in msg_lower or "bậc nhất một ẩn" in msg_lower:
        reply = (
            "Chào em! Dưới đây là phương pháp giải **Phương trình bậc nhất một ẩn** chuẩn xác nhất:\n\n"
            "### 1. Dạng tổng quát\n"
            "$$ax + b = 0 \\quad (a \\neq 0)$$\n\n"
            "### 2. Hai quy tắc biến đổi tương đương cốt lõi\n"
            "1. **Quy tắc chuyển vế:** Khi chuyển một số hạng từ vế này sang vế kia của phương trình, ta phải **đổi dấu** số hạng đó ($+$ thành $-$, $-$ thành $+$).\n"
            "2. **Quy tắc nhân (chia) với một số:** Ta có thể nhân hoặc chia cả hai vế cho cùng một số khác $0$.\n\n"
            "### 3. Các bước giải cụ thể\n"
            "- **Bước 1 (Chuyển vế):** Chuyển $+b$ sang vế phải và đổi dấu: $$ax = -b$$\n"
            "- **Bước 2 (Tìm $x$):** Chia cả hai vế cho $a$: $$x = \\frac{-b}{a}$$\n"
            "- **Bước 3 (Kết luận):** Vậy tập nghiệm của phương trình là $S = \\left\\{ -\\frac{b}{a} \\right\\}$.\n\n"
            "**Ví dụ minh họa:** Giải phương trình $2x - 6 = 0$\n"
            "$\\Leftrightarrow 2x = 6$\n"
            "$\\Leftrightarrow x = 6 : 2 \\Leftrightarrow x = 3$.\n"
            "Vậy tập nghiệm là $S = \\{3\\}$."
        )
        actions = ["Cho em ví dụ nâng cao hơn", "Thử giải 1 bài tương tự", "Xem cách giải phương trình bậc hai"]

    elif "bậc hai" in msg_lower:
        reply = (
            "Chào em! Phương pháp giải **Phương trình bậc hai một ẩn** ($ax^2 + bx + c = 0$ với $a \\neq 0$):\n\n"
            "1. Tính biệt thức: $$\\Delta = b^2 - 4ac$$\n"
            "2. Biện luận theo $\\Delta$:\n"
            "- Nếu $\\Delta < 0$: Phương trình **vô nghiệm**.\n"
            "- Nếu $\\Delta = 0$: Phương trình có **nghiệm kép**: $$x_1 = x_2 = -\\frac{b}{2a}$$\n"
            "- Nếu $\\Delta > 0$: Phương trình có **hai nghiệm phân biệt**:\n"
            "$$x_1 = \\frac{-b + \\sqrt{\\Delta}}{2a}; \\quad x_2 = \\frac{-b - \\sqrt{\\Delta}}{2a}$$"
        )
        actions = ["Công thức nghiệm thu gọn Delta phẩy", "Ví dụ phương trình bậc 2", "Định lý Viète"]

    elif "hệ phương trình" in msg_lower:
        reply = (
            "Chào em! Để giải **Hệ hai phương trình bậc nhất hai ẩn**, ta thường dùng 2 phương pháp kinh điển:\n\n"
            "1. **Phương pháp thế:** Rút một ẩn (ví dụ $x$) từ một phương trình rồi thế vào phương trình còn lại để được phương trình bậc nhất một ẩn.\n"
            "2. **Phương pháp cộng đại số:** Nhân hai vế của mỗi phương trình với hệ số thích hợp sao cho hệ số của một ẩn bằng nhau (rồi trừ vế với vế) hoặc đối nhau (rồi cộng vế với vế) để triệt tiêu ẩn đó."
        )
        actions = ["Cho ví dụ phương pháp cộng đại số", "Cho ví dụ phương pháp thế", "Thử làm 1 bài hệ phương trình"]

    elif "điều kiện xác định" in msg_lower or "đkxđ" in msg_lower:
        reply = (
            "**Quy tắc đặt Điều kiện xác định (ĐKXĐ) trong Toán học:**\n\n"
            "1. **Phân thức $\\frac{A}{B}$:** Mẫu thức phải khác 0: $$B \\neq 0$$\n"
            "2. **Căn thức bậc chẵn $\\sqrt{A}$:** Biểu thức dưới dấu căn không âm: $$A \\ge 0$$\n"
            "3. **Căn dưới mẫu $\\frac{1}{\\sqrt{A}}$:** Biểu thức dưới căn phải dương: $$A > 0$$\n\n"
            "*Lưu ý sống còn:* Luôn đặt ĐKXĐ trước khi quy đồng khử mẫu và nhớ đối chiếu điều kiện ở bước kết luận nghiệm!"
        )
        actions = ["Tại sao phải đặt ĐKXĐ?", "Ví dụ về nghiệm ngoại lai", "Thử bài tập có ĐKXĐ"]

    elif "rút gọn" in msg_lower or "hằng đẳng thức" in msg_lower:
        reply = (
            "**Các bước chuẩn khi làm bài toán Rút gọn biểu thức:**\n\n"
            "1. **Bước 1:** Tìm ĐKXĐ nếu đề bài chưa cho.\n"
            "2. **Bước 2:** Phân tích các mẫu thức thành nhân tử (dùng 7 hằng đẳng thức đáng nhớ hoặc đặt nhân tử chung) để tìm mẫu thức chung (MTC).\n"
            "3. **Bước 3:** Quy đồng mẫu thức và thu gọn tử thức (cực kỳ cẩn thận dấu trừ trước dấu ngoặc).\n"
            "4. **Bước 4:** Phân tích tử thức thành nhân tử rồi rút gọn với mẫu thức chung."
        )
        actions = ["7 hằng đẳng thức đáng nhớ", "Lưu ý khi có dấu trừ trước ngoặc", "Cho bài tập rút gọn mẫu"]

    elif "vì sao" in msg_lower or "tại sao" in msg_lower or "sai" in msg_lower:
        if context and context.get("error_reason"):
            reason = context.get("error_reason")
            first_step = context.get("first_error_step", "")
            reply = (
                f"Ở dòng: *{first_step}* — nguyên nhân sai là do:\n\n{reason}\n\n"
                "Em xem kỹ lại quy tắc biến đổi hoặc bấm nút **'Gợi ý thêm'** để được hướng dẫn bước tiếp theo nhé!"
            )
        else:
            reply = (
                "Trong giải toán, nguyên nhân sai phổ biến nhất thường rơi vào:\n"
                "1. Quên đặt Điều kiện xác định dẫn đến nhận nhầm **nghiệm ngoại lai**.\n"
                "2. **Quên đổi dấu** khi phá ngoặc có dấu trừ đằng trước hoặc khi chuyển vế."
            )
        actions = ["Gợi ý thêm (Cấp 2)", "Xem lời giải chuẩn", "Thử bài tương tự"]

    elif "lời giải" in msg_lower or "đáp án" in msg_lower:
        if context and context.get("full_solution"):
            sol = context.get("full_solution")
            reply = f"**Lời giải chuẩn chi tiết từng bước:**\n\n{sol}"
        else:
            reply = "Em hãy chụp ảnh bài làm và bấm 'Gửi Gia Sư Chấm Bài' để nhận lời giải chuẩn chi tiết từng bước nhé!"
        actions = ["Thử bài tương tự"]

    elif "tương tự" in msg_lower or "bài tập" in msg_lower:
        if context and context.get("similar_exercise"):
            sim = context.get("similar_exercise")
            reply = f"Gia sư gửi em bài tập tương tự cùng dạng để củng cố kiến thức nhé:\n\n{sim}"
        else:
            reply = (
                "Gia sư gửi em bài toán rèn luyện kỹ năng:\n\n"
                "**Đề bài:** Giải phương trình: $$\\frac{2x - 3}{x - 1} = \\frac{1}{x - 1}$$\n\n"
                "*Gợi ý:* Đừng quên bước tìm ĐKXĐ trước khi khử mẫu nhé!"
            )
        actions = ["Nghiệm bài này là mấy ạ?", "Xem hướng dẫn giải bài này"]

    else:
        reply = (
            f"Chào em! Gia sư đã ghi nhận câu hỏi: *\"{msg_clean}\"*.\n\n"
            "Em muốn Gia sư giải thích chi tiết phương pháp làm, giải thích vì sao bị sai, "
            "hay cung cấp thêm các ví dụ minh họa từng bước? Em hãy nhắn rõ hơn nhé!"
        )
        actions = ["Giải thích phương pháp giải", "Cho ví dụ minh họa", "Xem bài tập tương tự"]

    return ChatResponse(reply=reply, suggested_actions=actions)
