"""
run.py - File khởi động 1 chạm ứng dụng "Gia Sư Chấm Bài Qua Ảnh"
Chạy lệnh: python run.py
"""

import sys
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
import uvicorn
from backend.app.config import HOST, PORT, DEBUG

def main():
    print("=" * 60)
    print("  GIA SU CHAM BAI QUA ANH (AI Vision Math Tutor)")
    print("  Tuan thu nghiem ngat Rules/AGENTS.md")
    print("=" * 60)
    print(f"  [+] Server khoi dong tai: http://{HOST}:{PORT}")
    print(f"  [+] API Docs (Swagger):  http://{HOST}:{PORT}/docs")
    print(f"  [+] SymPy Engine:         SAN SANG KIEM CHUNG PHEP TINH")
    print("=" * 60)
    print("  Nhan Ctrl + C de dung server.\n")

    uvicorn.run(
        "backend.main:app",
        host=HOST,
        port=PORT,
        reload=DEBUG
    )

if __name__ == "__main__":
    main()
