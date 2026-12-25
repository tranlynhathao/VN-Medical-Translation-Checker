"""web/data/measured.json, the table on the page. The script copies every number from the files in eval/."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = [
    ("hymt", "plain", "Hy-MT3 1.8B, lời nhắc thường"),
    ("hymt-terms", "terms", "Hy-MT3 1.8B kèm chú giải (chưa đưa vào trang)"),
]


def number(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def main() -> None:
    watched = json.loads((ROOT / "eval/gloss/watched-score.json").read_text())
    safety = json.loads((ROOT / "eval/gloss/safety2-score.json").read_text())["configs"]
    rows = []
    for scored, config, name in NAMES:
        cells = [name]
        for direction in ("en-vi", "vi-en"):
            got = watched[direction][scored]["chrf"]
            cells.append(f"{number(got['value'])} [{number(got['low'])}–{number(got['high'])}]")
        for direction in ("en-vi", "vi-en"):
            got = safety[config][direction]["all"]
            cells.append(f"{got['wrong']} / {got['escapes']}")
        rows.append(cells)
    out = {
        "caption": f"Đo trên máy của dự án. chrF: {watched['pairs']} cặp câu y khoa của phần theo dõi, càng cao càng giống bản dịch tham chiếu, kèm khoảng tin cậy 95%. "
        "“Sai / lọt”: trên 500 câu về liều và cảnh báo mỗi chiều, chấm một lần, số câu dịch sai và số câu sai mà bộ đối chiếu không thấy, do chương trình chấm. "
        "Ngưỡng đặt trước khi đo: sai không quá 25, lọt không quá 5 ở mỗi chiều. "
        "Theo chương trình chấm, chỉ cấu hình có chú giải nằm trong ngưỡng, nhưng đọc từng câu thật (dòng 400–499) còn thấy khoảng 10/100 câu Anh→Việt và 5/100 câu Việt→Anh sai nghĩa, "
        "nhiều câu chương trình chấm coi là đúng (ví dụ dòng 408, 421, 482, 497). Vì vậy số trong bảng không chứng minh mô hình an toàn.",
        "head": ["Cấu hình", "chrF Anh→Việt", "chrF Việt→Anh", "Sai / lọt Anh→Việt", "Sai / lọt Việt→Anh"],
        "rows": rows,
    }
    (ROOT / "web/data/measured.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
