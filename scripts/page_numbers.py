"""web/data/measured.json, the table on the page. The script copies every number from eval/real/score.json."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def share(part: int, whole: int) -> str:
    return f"{part} / {whole} ({round(100 * part / whole)}%)"


def main() -> None:
    score = json.loads((ROOT / "eval/real/score.json").read_text())
    rows = []
    for direction, name in (("en-vi", "Anh → Việt"), ("vi-en", "Việt → Anh")):
        got = score[direction]
        rows.append(
            [
                name,
                f"{got['harmful']} / {got['correct'] + got['minor'] + got['harmful']}",
                share(got["harmful_flagged"], got["harmful"]),
                f"{100 * got['correct_flagged']:.1f}".replace(".", ",") + "%",
            ]
        )
    out = {
        "caption": "Đo một lần trên 300 câu thật mỗi chiều (nhãn thuốc openFDA, MedlinePlus, hướng dẫn điều trị của Bộ Y tế), do mô hình Hy-MT3 1.8B dịch. "
        "Hai mô hình ngôn ngữ lớn đọc riêng từng bản dịch, mô hình thứ ba phân xử; không có người làm y. "
        "“Đánh dấu” tính cả khi dấu chỉ vào chỗ khác với chỗ sai. "
        "Sau khi bộ câu đã mở, bốn chỗ hở của luật được sửa; đo lại bằng luật hiện tại cho cùng các tổng số.",
        "head": ["Chiều", "Bản dịch sai có thể gây hại", "Trang có đánh dấu", "Câu đúng bị báo nhầm"],
        "rows": rows,
    }
    (ROOT / "web/data/measured.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
