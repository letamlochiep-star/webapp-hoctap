"""
test_app.py - Kiểm thử tự động toàn diện hệ thống Gia Sư Chấm Bài Qua Ảnh
Xác minh đầy đủ 9 trường JSON chuẩn, hỗ trợ cả Base64 & Upload file, và hội thoại Socratic.
"""

import sys
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

import base64
import io
from starlette.testclient import TestClient
from backend.main import app

REQUIRED_FIELDS = [
    "status",
    "ocr_summary",
    "good_points",
    "first_error_step",
    "error_reason",
    "hint_level_1",
    "hint_level_2",
    "full_solution",
    "similar_exercise"
]

def run_tests():
    client = TestClient(app)

    print("=" * 60)
    print("BAT DAU KIEM THU TU DONG HE THONG GIA SU CHAM BAI QUA ANH")
    print("=" * 60)

    # TEST 1: Health Check
    print("\n[TEST 1] Kiem tra Health Check Endpoint (/api/health)...")
    res = client.get("/api/health")
    assert res.status_code == 200, f"Health check loi: {res.text}"
    print("-> Health check THANH CONG:", res.json())

    # TEST 2: Cham bai qua Sample ID (Mẫu 1: Quên ĐKXĐ)
    print("\n[TEST 2] Kiem tra cham bai Mau 1 (Quen DKXD) qua Form Data...")
    res = client.post("/api/grade", data={"sample_id": "sample-dkxd", "mode": "tutor"})
    assert res.status_code == 200, f"Cham mau 1 loi: {res.text}"
    data = res.json()

    # Kiem tra day du 9 truong JSON bat buoc
    for f in REQUIRED_FIELDS:
        assert f in data, f"Thieu truong bat buoc: {f}"
    assert data["status"] == "error", f"Trang thai phai la 'error', nhan duoc: {data['status']}"
    assert "x = 2" in data["first_error_step"], "Phai bat dung dong sai ket luan x = 2!"
    print("-> Mau 1 THANH CONG! Day du 9 truong JSON.")
    print("   Trang thai:", data["status"])
    print("   Loi sai dau tien:", data["first_error_step"])

    # TEST 3: Cham bai qua Upload File anh binary (Multipart/Form-data)
    print("\n[TEST 3] Kiem tra cham bai bang File Upload thuc te...")
    # Tạo ảnh PNG hợp lệ 1x1 pixel
    valid_png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    dummy_png = base64.b64decode(valid_png_b64)
    files = {"image": ("bai_tap_rut_gon.png", io.BytesIO(dummy_png), "image/png")}
    res = client.post("/api/grade", files=files, data={"note": "Em lam bai rut gon hang dang thuc", "mode": "fast"})
    assert res.status_code == 200, f"Upload loi: {res.text}"
    data = res.json()
    for f in REQUIRED_FIELDS:
        assert f in data, f"Thieu truong bat buoc trong ket qua upload: {f}"
    print("-> File Upload THANH CONG! Che do Chấm nhanh tra ve loi giai:", data["full_solution"][:60], "...")

    # TEST 4: Cham bai qua JSON Payload chua Base64 string
    print("\n[TEST 4] Kiem tra cham bai qua JSON Body Base64...")
    b64_str = "data:image/png;base64," + base64.b64encode(dummy_png).decode("utf-8")
    payload = {
        "image_base64": b64_str,
        "file_name": "bai_he_phuong_trinh.png",
        "note": "Giai he phuong trinh bang cong dai so",
        "mode": "tutor"
    }
    res = client.post("/api/grade", json=payload)
    assert res.status_code == 200, f"Base64 JSON loi: {res.text}"
    data = res.json()
    for f in REQUIRED_FIELDS:
        assert f in data, f"Thieu truong bat buoc trong Base64: {f}"
    print("-> Base64 JSON THANH CONG! Status:", data["status"])

    # TEST 5: Kiem tra truong hop anh mo -> need_retake
    print("\n[TEST 5] Kiem tra truong hop anh mo / yeu cau chup lai (need_retake)...")
    res = client.post("/api/grade", data={"note": "Anh hoi bi mo va thieu de thay oi", "mode": "tutor", "sample_id": ""}, files={"image": ("mo.png", io.BytesIO(dummy_png), "image/png")})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "need_retake", f"Phai tra ve need_retake, nhung lai tra ve {data['status']}"
    print("-> need_retake THANH CONG! Huong dan chup lai:", data["hint_level_1"][:60], "...")

    # TEST 6: Kiem tra hoi thoai Socratic (/api/chat) theo ngu canh
    print("\n[TEST 6] Kiem tra hoi thoai Gia su Socratic (/api/chat)...")
    chat_res = client.post("/api/chat", json={
        "message": "Vi sao buoc do lai bi sai a?",
        "mode": "tutor",
        "context": {
            "first_error_step": "x = 2",
            "error_reason": "Quen DKXD x != 2 lam mau bang 0"
        }
    })
    assert chat_res.status_code == 200, f"Chat loi: {chat_res.text}"
    chat_data = chat_res.json()
    assert "reply" in chat_data and len(chat_data["reply"]) > 10
    print("-> Chat Socratic THANH CONG! Gia su tra loi:", chat_data["reply"][:70], "...")

    # TEST 7: Kiem tra phuc vu Frontend index.html
    print("\n[TEST 7] Kiem tra phuc vu giao dien Frontend tai GET / ...")
    res_index = client.get("/")
    assert res_index.status_code == 200
    assert "Gia S\u01b0 Ch\u1ea5m B\u00e0i Qua \u1ea2nh" in res_index.text
    print("-> Giao dien Frontend index.html san sang!")

    print("\n" + "=" * 60)
    print(">>> KET LUAN: TAT CA 7/7 TEST CASES DEU DAT 100% THANH CONG! <<<")
    print("=" * 60)

if __name__ == "__main__":
    run_tests()
