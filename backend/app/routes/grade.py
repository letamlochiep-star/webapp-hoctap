from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Request
from typing import Optional
from ..schemas import GradingResponse, Base64GradingRequest
from ..services.ai_tutor import grade_student_work, clean_base64_data

router = APIRouter(prefix="/api", tags=["Grading"])

@router.post("/grade", response_model=GradingResponse)
async def grade_endpoint(
    request: Request,
    image: Optional[UploadFile] = File(None),
    image_base64: Optional[str] = Form(None),
    note: str = Form(""),
    mode: str = Form("tutor"),
    sample_id: Optional[str] = Form(None)
):
    """
    API tiếp nhận ảnh bài làm học sinh qua Upload file, Base64 hoặc mã ảnh mẫu.
    Hỗ trợ cả multipart/form-data và application/json.
    Trả về đúng 9 trường JSON chuẩn:
    status, ocr_summary, good_points, first_error_step, error_reason,
    hint_level_1, hint_level_2, full_solution, similar_exercise.
    """
    try:
        content_type = request.headers.get("content-type", "")

        # Xử lý nếu client gửi application/json
        if "application/json" in content_type:
            body = await request.json()
            b64 = body.get("image_base64", "")
            file_name = body.get("file_name", "bai_lam.png")
            note_val = body.get("note", "")
            mode_val = body.get("mode", "tutor")
            sample_val = body.get("sample_id", None)

            if sample_val:
                return await grade_student_work(b"sample", sample_val, note_val, mode_val)

            if not b64:
                raise HTTPException(status_code=400, detail="Thiếu trường 'image_base64' trong JSON body.")

            img_bytes, _ = clean_base64_data(b64)
            return await grade_student_work(img_bytes, file_name, note_val, mode_val)

        # Xử lý nếu client gửi multipart/form-data
        if sample_id:
            return await grade_student_work(b"sample", sample_id, note, mode)

        if image_base64:
            img_bytes, _ = clean_base64_data(image_base64)
            return await grade_student_work(img_bytes, "upload_base64.png", note, mode)

        if image:
            img_bytes = await image.read()
            return await grade_student_work(img_bytes, image.filename or "upload.png", note, mode)

        raise HTTPException(status_code=400, detail="Vui lòng cung cấp tệp ảnh tải lên, chuỗi base64 hoặc chọn ảnh mẫu.")

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Lỗi hệ thống khi chấm bài: {str(exc)}")
