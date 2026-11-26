from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from .app.config import STATIC_DIR, DEBUG
from .app.routes import grade, chat

app = FastAPI(
    title="Gia Sư Chấm Bài Qua Ảnh - API",
    description="Backend ứng dụng chấm bài qua ảnh, kiểm chứng tính toán bằng Python/SymPy và hỗ trợ 2 chế độ Gia sư / Chấm nhanh.",
    version="1.0.0",
    debug=DEBUG
)

# Cấu hình CORS để frontend giao tiếp dễ dàng
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký các router API
app.include_router(grade.router)
app.include_router(chat.router)

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Gia Sư Chấm Bài Qua Ảnh",
        "version": "1.0.0",
        "math_engine": "SymPy Active"
    }

# Phục vụ giao diện Frontend tĩnh
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    async def serve_index():
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return {"message": "Frontend index.html chưa sẵn sàng"}
