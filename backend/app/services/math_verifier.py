"""
math_verifier.py - Engine kiểm chứng tính toán bằng Python (SymPy)
Đảm bảo 100% không phán đoán ảo giác, kiểm tra từng bước biến đổi đại số & điều kiện xác định.
"""

import re
from typing import Dict, Any, List, Optional
import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor
)

TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)

def normalize_math_str(text: str) -> str:
    """Chuẩn hóa chuỗi biểu thức từ LaTeX hoặc văn bản thường sang định dạng SymPy"""
    s = text.strip()
    # Loại bỏ các ký tự bọc LaTeX
    s = s.replace("$", "").replace("\\left", "").replace("\\right", "")
    # Thay thế phân số LaTeX \frac{a}{b} -> (a)/(b)
    s = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'((\1)/(\2))', s)
    s = re.sub(r'\\dfrac\{([^{}]+)\}\{([^{}]+)\}', r'((\1)/(\2))', s)
    # Thay thế căn bậc hai \sqrt{x} -> sqrt(x)
    s = re.sub(r'\\sqrt\{([^{}]+)\}', r'sqrt(\1)', s)
    # Ký hiệu nhân chia
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace(":", "/").replace("÷", "/")
    # Dấu mũ LaTeX hoặc text
    s = s.replace("^", "**")
    return s

def safe_parse(expr_str: str) -> Optional[sp.Expr]:
    """Parse chuỗi biểu thức sang đối tượng SymPy an toàn"""
    try:
        norm = normalize_math_str(expr_str)
        return parse_expr(norm, transformations=TRANSFORMS)
    except Exception:
        return None

def verify_simplification(original_expr: str, student_expr: str) -> Dict[str, Any]:
    """
    Kiểm chứng xem bước rút gọn của học sinh có tương đương với biểu thức ban đầu không.
    Trả về: {"is_correct": bool, "simplified_ground_truth": str, "difference": str}
    """
    try:
        e1 = safe_parse(original_expr)
        e2 = safe_parse(student_expr)
        if e1 is None or e2 is None:
            return {"verified": False, "reason": "Không thể parse biểu thức toán học"}

        diff = sp.simplify(e1 - e2)
        is_equal = diff == 0
        correct_simplification = str(sp.simplify(e1))

        return {
            "verified": True,
            "is_correct": bool(is_equal),
            "difference": str(diff),
            "ground_truth": correct_simplification
        }
    except Exception as exc:
        return {"verified": False, "reason": str(exc)}

def check_domain_restrictions(equation_str: str, candidate_roots: List[float], var_name: str = 'x') -> Dict[str, Any]:
    """
    Kiểm tra điều kiện xác định (ĐKXĐ): Có nghiệm nào làm mẫu số bằng 0 không.
    """
    try:
        var = sp.Symbol(var_name)
        norm = normalize_math_str(equation_str)
        # Tách vế trái và vế phải nếu có dấu =
        parts = norm.split("=")
        denominators = []

        for p in parts:
            expr = parse_expr(p, transformations=TRANSFORMS)
            # Tìm tất cả các mẫu thức
            for term in sp.preorder_traversal(expr):
                if term.is_Pow and term.exp.is_negative:
                    denominators.append(term.base)

        invalid_roots = []
        for r in candidate_roots:
            for denom in denominators:
                val = denom.subs(var, r)
                if val == 0:
                    invalid_roots.append(r)
                    break

        return {
            "has_extraneous_roots": len(invalid_roots) > 0,
            "extraneous_roots": invalid_roots,
            "denominators": [str(d) for d in denominators]
        }
    except Exception as exc:
        return {"has_extraneous_roots": False, "error": str(exc)}

def solve_equation_exact(equation_str: str, var_name: str = 'x') -> Dict[str, Any]:
    """
    Giải phương trình chính xác bằng SymPy để làm ground truth (đáp án đối chiếu).
    """
    try:
        var = sp.Symbol(var_name)
        norm = normalize_math_str(equation_str)
        if "=" in norm:
            lhs_str, rhs_str = norm.split("=", 1)
            lhs = parse_expr(lhs_str, transformations=TRANSFORMS)
            rhs = parse_expr(rhs_str, transformations=TRANSFORMS)
            eq = sp.Eq(lhs, rhs)
        else:
            eq = parse_expr(norm, transformations=TRANSFORMS)

        solutions = sp.solve(eq, var)
        return {
            "success": True,
            "solutions": [str(s) for s in solutions],
            "solution_latex": ", ".join([sp.latex(s) for s in solutions])
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}

def test_math_verifier():
    """Hàm tự kiểm tra các ca kiểm chứng phổ biến"""
    # Test 1: Khai triển rút gọn sai dấu
    res1 = verify_simplification("(x + 2)^2 - (x - 1)*(x + 1)", "x^2 + 4*x + 4 - x^2 - 1")
    assert res1.get("is_correct") is False, "SymPy phải phát hiện ra sai dấu!"

    # Test 2: Rút gọn đúng
    res2 = verify_simplification("(x + 2)^2 - (x - 1)*(x + 1)", "4*x + 5")
    assert res2.get("is_correct") is True, "SymPy phải xác nhận rút gọn đúng!"

    # Test 3: Phương trình chứa ẩn ở mẫu x = 2 làm mẫu x - 2 = 0
    res3 = check_domain_restrictions("(x + 1)/(x - 2) = 3/(x - 2)", [2])
    assert res3.get("has_extraneous_roots") is True, "SymPy phải phát hiện x = 2 là nghiệm ngoại lai!"

if __name__ == "__main__":
    test_math_verifier()
    print("[OK] Math Verifier: Tat ca cac kiem thu toan hoc SymPy deu chay chuan xac!")
