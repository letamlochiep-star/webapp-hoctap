import os
from pathlib import Path
from dotenv import load_dotenv

# Tìm file .env từ thư mục gốc dự án
BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=True)

raw_keys = os.getenv("GEMINI_API_KEY", "").strip()

# Hỗ trợ nhiều key cách nhau bằng dấu chấm phẩy ';' hoặc dấu phẩy ','
GEMINI_API_KEYS = [k.strip() for k in raw_keys.replace(",", ";").split(";") if k.strip()]
GEMINI_API_KEY = GEMINI_API_KEYS[0] if GEMINI_API_KEYS else ""

_current_key_idx = 0

def get_gemini_api_key() -> str:
    """Lấy key khả dụng từ pool khóa API"""
    global _current_key_idx
    if not GEMINI_API_KEYS:
        return ""
    key = GEMINI_API_KEYS[_current_key_idx % len(GEMINI_API_KEYS)]
    return key

def rotate_gemini_api_key() -> str:
    """Chuyển sang key tiếp theo khi gặp giới hạn rate limit (429)"""
    global _current_key_idx
    if not GEMINI_API_KEYS:
        return ""
    _current_key_idx = (_current_key_idx + 1) % len(GEMINI_API_KEYS)
    return GEMINI_API_KEYS[_current_key_idx]

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))
DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")

# Đường dẫn tới thư mục giao diện tĩnh
STATIC_DIR = BASE_DIR / "frontend"
RULES_FILE = BASE_DIR / "Rules" / "AGENTS.md"
