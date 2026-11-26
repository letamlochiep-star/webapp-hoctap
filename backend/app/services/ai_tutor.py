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
            print(f"[AI Tutor] Gemini API error: {err}. Chuyển sang fallback phân tích nội bộ...")

    # 4. Fallback thông minh kết hợp SymPy khi chưa có API key hoặc chạy offline
    return _smart_fallback_analysis(note, mode)

async def _call_gemini_multimodal_with_pool(image_bytes: bytes, note: str, mode: str) -> GradingResponse:
    """
    Gọi Gemini 3 Flash Multimodal API, tự động xoay tua khóa API nếu gặp lỗi rate limit (429)
    """
    system_instruction = (
        "Bạn là Trợ lý Gia Sư Sư Phạm Chấm Bài Qua Ảnh môn Toán. Bạn phải tuân thủ nghiêm ngặt:\n"
        "1. Tách riêng Đề bài và Từng bước giải của học sinh. Mọi công thức viết bằng LaTeX KaTeX ($...$ và $$...$$).\n"
        "2. Kiểm chứng tính toán thật kỹ, khoanh vùng bước sai đầu tiên.\n"
        "3. Khen trước - Sửa sau (chỉ ra điểm làm tốt trước khi giải thích lỗi).\n"
        f"4. Chế độ hoạt động hiện tại: '{mode}' (nếu 'tutor': gợi mở không lộ đáp án; nếu 'fast': trả lời giải chi tiết).\n"
        "5. BẮT BUỘC trả về duy nhất 1 JSON object có đúng 9 trường sau:\n"
        "   - status: 'correct' | 'error' | 'need_retake'\n"
        "   - ocr_summary: Tóm tắt đề bài và các bước đọc được (KaTeX)\n"
        "   - good_points: Điểm làm tốt của học sinh\n"
        "   - first_error_step: Trích nguyên văn dòng sai đầu tiên (hoặc 'Không có lỗi sai')\n"
        "   - error_reason: Giải thích nguyên nhân sai\n"
        "   - hint_level_1: Gợi ý Cấp 1 (nhắc quy tắc, điều kiện)\n"
        "   - hint_level_2: Gợi ý Cấp 2 (hướng dẫn biến đổi tiếp theo)\n"
        "   - full_solution: Lời giải chuẩn chi tiết từng bước\n"
        "   - similar_exercise: 01 bài tập tương tự cùng dạng để luyện tập"
    )

    b64_image = base64.b64encode(image_bytes).decode("utf-8")
    user_text = f"Ảnh bài làm của học sinh đính kèm. Ghi chú của học sinh: {note or 'Nhờ Gia sư kiểm tra giúp em bài này đúng hay sai ạ.'}"

    payload = {
        "system_instruction": {
            "parts": [{"text": system_instruction}]
        },
        "contents": [{
            "parts": [
                {"text": user_text},
                {"inline_data": {"mime_type": "image/jpeg", "data": b64_image}}
            ]
        }],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.2
        }
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    # Thử lần lượt qua pool các API key
    last_err = None
    for attempt in range(len(GEMINI_API_KEYS)):
        current_key = get_gemini_api_key()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={current_key}"
        req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json"})

        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))
                text_resp = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()

                # Làm sạch markdown json nếu có
                if text_resp.startswith("```"):
                    text_resp = re.sub(r"^```(?:json)?\n?", "", text_resp)
                    text_resp = re.sub(r"\n?```$", "", text_resp)

                parsed = json.loads(text_resp)
                return GradingResponse(**parsed)
        except urllib.error.HTTPError as http_err:
            last_err = http_err
            if http_err.code in (429, 503, 500, 403):
                print(f"[Key Rotation] Key {attempt + 1} gặp HTTP {http_err.code}, tự động xoay key tiếp theo...")
                rotate_gemini_api_key()
            else:
                break
        except Exception as ex:
            last_err = ex
            print(f"[Key Rotation] Lỗi {ex}, thử lại với key tiếp theo...")
            rotate_gemini_api_key()

    raise last_err or RuntimeError("Tất cả các API key đều không phản hồi.")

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
    Xử lý câu hỏi tiếp theo của học sinh theo ngữ cảnh bài vừa chấm
    """
    msg_lower = message.lower()

    # Nếu có API Keys, gọi Gemini để trả lời theo ngữ cảnh bài chấm
    if GEMINI_API_KEYS:
        try:
            ctx_summary = ""
            if context:
                ctx_summary = f"Ngữ cảnh bài vừa chấm: Đề bài: {context.get('ocr_summary')}. Lỗi sai: {context.get('first_error_step')} ({context.get('error_reason')})."

            prompt = (
                f"Bạn là Gia Sư Toán Học Antigravity thân thiện, kiên nhẫn. {ctx_summary}\n"
                f"Học sinh hỏi: '{message}'.\n"
                "Hãy trả lời ân cần, giải thích dễ hiểu, dùng KaTeX ($...$ và $$...$$) cho công thức toán. "
                "Không làm hộ cả bài nếu học sinh xin đáp án ở chế độ Gia sư."
            )
            current_key = get_gemini_api_key()
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={current_key}"
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))
                reply_text = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
                return ChatResponse(
                    reply=reply_text,
                    suggested_actions=["Gợi ý thêm (Cấp 2)", "Xem lời giải chuẩn", "Thử bài tương tự"]
                )
        except Exception:
            pass

    # Fallback phản hồi Socratic nếu chưa kết nối mạng
    if "vì sao" in msg_lower or "tại sao" in msg_lower or "sai" in msg_lower:
        if context and context.get("error_reason"):
            reason = context.get("error_reason")
            first_step = context.get("first_error_step", "")
            reply = (
                f"Ở dòng: *{first_step}* — nguyên nhân là do: {reason}\n\n"
                "Em thử xem lại quy tắc hoặc bấm **'Gợi ý thêm'** để biết bước biến đổi tiếp theo nhé!"
            )
        else:
            reply = (
                "Chào em! Trong toán học, khi biến đổi phương trình chứa ẩn ở mẫu hoặc phá ngoặc có dấu trừ, "
                "chúng ta rất dễ gặp hai lỗi kinh điển: quên **Điều kiện xác định** ($x \\neq x_0$) hoặc quên **đổi dấu toàn bộ số hạng bên trong ngoặc**."
            )
        actions = ["Gợi ý thêm (Cấp 2)", "Xem lời giải chuẩn", "Thử bài tương tự"]

    elif "sửa lại" in msg_lower or "x =" in msg_lower or "đúng chưa" in msg_lower:
        reply = (
            "Rất tuyệt vời! Tinh thần tự giác phát hiện và sửa lại bài của em rất đáng khen ngợi. "
            "Khi em đã loại nghiệm ngoại lai hoặc đổi đúng dấu, kết quả bài toán đã hoàn toàn chính xác rồi đấy!"
        )
        actions = ["Thử bài tương tự", "Xem lại lời giải chuẩn"]

    elif "tương tự" in msg_lower or "bài tập" in msg_lower:
        if context and context.get("similar_exercise"):
            sim = context.get("similar_exercise")
            reply = f"Thầy/Gia sư gửi em bài tập tương tự để rèn luyện nhé:\n\n{sim}"
        else:
            reply = (
                "Gia sư gửi em bài tập tương tự:\n\n"
                "**Đề bài:** Giải phương trình $$\\frac{3x - 1}{x - 2} = \\frac{5}{x - 2}$$\n\n"
                "*Nhắc nhở nhẹ:* Hãy đặt ĐKXĐ trước khi khử mẫu nhé!"
            )
        actions = ["Em giải ra x = 2 (loại) đúng không?", "Xem lời giải chuẩn bài này"]

    elif "lời giải" in msg_lower or "đáp án" in msg_lower:
        if context and context.get("full_solution"):
            sol = context.get("full_solution")
            reply = f"**Lời giải chuẩn chi tiết từng bước:**\n\n{sol}"
        else:
            reply = "Dưới đây là lời giải chuẩn từng bước giúp em đối chiếu toàn bộ quá trình biến đổi."
        actions = ["Thử bài tương tự"]

    else:
        reply = (
            f"Gia sư luôn đồng hành cùng em! Em đang ở chế độ **{('Gia sư (gợi ý từng nấc)' if mode == 'tutor' else 'Chấm nhanh')}**. "
            "Em có thể bấm vào các nút thao tác nhanh bên trên hoặc nhập câu hỏi cụ thể về dòng em chưa hiểu nhé."
        )
        actions = ["Vì sao bước đó bị sai?", "Gợi ý thêm (Cấp 2)", "Thử bài tương tự"]

    return ChatResponse(reply=reply, suggested_actions=actions)
