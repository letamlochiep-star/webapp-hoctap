# 🎓 Gia Sư Chấm Bài Qua Ảnh (AI Vision Math Tutor)

Ứng dụng web trợ lý giáo dục chấm bài tập toán qua ảnh chụp, tự động phát hiện lỗi sai đầu tiên, kiểm chứng tính toán bằng Python engine và phản hồi theo phương pháp sư phạm hiện đại.

---

## 🌟 Tính năng nổi bật (Tuân thủ [Rules/AGENTS.md](Rules/AGENTS.md))

1. **OCR & Tách bước giải độc lập:** Tự động tách riêng **Đề bài** và **Từng bước giải** của học sinh. Nếu ảnh bị mờ, chụp thiếu góc hoặc mất đề bài, hệ thống dừng chấm và yêu cầu học sinh chụp lại (`need_retake`).
2. **Kiểm chứng tính toán bằng Python (SymPy Engine):** Giải quyết triệt để vấn đề "ảo giác tính nhẩm" của LLM bằng cách dùng mã nguồn Python SymPy để kiểm tra tính tương đương của từng bước biến đổi đại số và phát hiện nghiệm ngoại lai vi phạm Điều kiện xác định (ĐKXĐ).
3. **Sư phạm "Khen trước - Sửa sau":** Luôn ghi nhận điểm làm tốt, khoanh vùng chính xác dòng sai đầu tiên và giải thích nguyên nhân bằng ngôn ngữ khích lệ.
4. **Hỗ trợ 2 chế độ học tập:**
   - **Chế độ Gia sư (`tutor`):** Phương pháp gợi mở (Socratic), đưa ra Gợi ý Cấp 1, Gợi ý Cấp 2, không làm hộ hay lộ đáp án ngay, kèm 01 bài tập tương tự.
   - **Chấm nhanh (`fast`):** Trả ngay bảng đúng/sai từng bước + Lời giải chuẩn chi tiết.
5. **Hiển thị KaTeX sắc nét:** 100% công thức toán học, phân số, căn thức, hệ phương trình hiển thị chuẩn KaTeX ($...$ và $$...$$).
6. **Hỗ trợ Dán ảnh từ Clipboard (Ctrl+V) & Kéo thả (Drag & Drop):** Tiện lợi khi học sinh chụp màn hình hoặc tải ảnh bài làm.

---

## 🛠️ Cài đặt & Khởi động nhanh (1 Lệnh duy nhất)

### Yêu cầu:
- Python 3.10+ (Đã hỗ trợ hoàn hảo Python 3.14)

### Bước 1: Cài đặt thư viện
```bash
pip install -r requirements.txt
```

### Bước 2: Chạy ứng dụng
```bash
python run.py
```

Ứng dụng sẽ chạy tại: **http://127.0.0.1:8000**  
Tài liệu API (Swagger UI): **http://127.0.0.1:8000/docs**

---

## ⚙️ Cấu hình API Key (Tùy chọn)

- Sao chép file `.env.example` thành `.env`:
  ```bash
  copy .env.example .env
  ```
- Mở `.env` và điền `GEMINI_API_KEY`:
  ```ini
  GEMINI_API_KEY=your_actual_gemini_api_key_here
  ```
- *Lưu ý:* Nếu không điền API Key, hệ thống vẫn hoạt động mượt mà với 3 bộ bài tập toán mẫu mô phỏng trang vở kẻ ngang và bộ phân tích SymPy nội bộ!

---

## 📁 Cấu trúc thư mục

```
d:/CHAT-BOT/hoi-bai-8/
├── Rules/
│   └── AGENTS.md                  # Quy tắc sư phạm AI & JSON schema chuẩn
├── backend/
│   ├── app/
│   │   ├── config.py              # Đọc .env, thiết lập Gemini API key, Host, Port
│   │   ├── schemas.py             # Pydantic models (GradingResult, ChatRequest...)
│   │   ├── services/
│   │   │   ├── math_verifier.py   # Engine Python/SymPy kiểm chứng phép tính
│   │   │   └── ai_tutor.py        # Logic sư phạm, OCR Vision & xử lý ngữ cảnh
│   │   └── routes/
│   │       ├── grade.py           # API POST /api/grade & POST /api/verify-math
│   │       └── chat.py            # API POST /api/chat (hội thoại Gia sư)
│   └── main.py                    # Khởi tạo FastAPI app, CORS, mount static frontend
├── frontend/
│   └── index.html                 # Giao diện SPA (Tailwind CSS, KaTeX, Lucide, Canvas)
├── requirements.txt               # Danh sách thư viện phụ thuộc
├── .env.example                   # Mẫu file môi trường
├── run.py                         # File kích hoạt chạy 1 lệnh duy nhất
└── README.md                      # Hướng dẫn chi tiết
```
