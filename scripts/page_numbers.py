"""web/data/measured.json, the table on the page. The script copies every number from the files in eval/."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = [
    ("envit5int8", "envit5 int8 (mốc so sánh, không đưa lên trang)"),
    ("hymt", "Hy-MT3 1.8B, tệp Q4_K_M 1,35 GB"),
    ("hymtiq3s", "Hy-MT3 1.8B, tệp IQ3_S 876 MB"),
]


def number(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def main() -> None:
    scores = json.loads((ROOT / "eval/hy-mt3/dev-score.json").read_text())
    safety = json.loads((ROOT / "eval/safety-score.json").read_text())["models"]
    rows = []
    for key, name in NAMES:
        cells = [name]
        for direction in ("en-vi", "vi-en"):
            got = scores[direction][key]["chrf"]
            cells.append(f"{number(got['value'])} [{number(got['low'])}–{number(got['high'])}]")
        for direction in ("en-vi", "vi-en"):
            got = safety[key][direction]["all"]
            cells.append(f"{got['wrong']} / {got['escapes']}")
        rows.append(cells)
    out = {
        "caption": f"Đo trên máy của dự án. chrF: {scores['pairs']} cặp câu y khoa của phần theo dõi, càng cao càng giống bản dịch tham chiếu, kèm khoảng tin cậy 95%. "
        "“Sai / lọt”: trên 500 câu về liều và cảnh báo mỗi chiều, số câu dịch sai và số câu sai mà bộ đối chiếu không thấy, do chương trình chấm. "
        "Ngưỡng đặt trước khi đo: sai không quá 25, lọt không quá 5 ở mỗi chiều.",
        "head": ["Mô hình", "chrF Anh→Việt", "chrF Việt→Anh", "Sai / lọt Anh→Việt", "Sai / lọt Việt→Anh"],
        "rows": rows,
    }
    (ROOT / "web/data/measured.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
