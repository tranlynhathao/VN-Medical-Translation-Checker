"""web/data/measured.json, the table on the page, from eval/baselines.json. The script copies every number from that file."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = [
    ("page", "OPUS-MT trên trang này (int8)"),
    ("opus", "OPUS-MT, bản đầy đủ"),
    ("envit5", "envit5, chưa học thêm"),
    ("hymt", "Hy-MT3 1.8B (lớn hơn, không chạy trên trang)"),
]


def number(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def main() -> None:
    report = json.loads((ROOT / "eval/baselines.json").read_text())
    rows = []
    for key, name in NAMES:
        cells = [name]
        for direction in ("en-vi", "vi-en"):
            got = report[direction][key]
            score = got["chrf"]
            cells.append(f"{number(score['value'])} [{number(score['low'])}–{number(score['high'])}]")
            cells.append(f"{got['flagged_count']['any']}")
        rows.append(cells)
    out = {
        "caption": f"Đo trên {report['pairs']} cặp câu y khoa ({report['blocks']} khối) của phần theo dõi. chrF càng cao càng giống bản dịch tham chiếu, "
        f"kèm khoảng tin cậy 95%. “Câu bị đánh dấu”: số câu bộ đối chiếu thấy lệch; chính các bản tham chiếu cũng bị đánh dấu "
        f"{report['en-vi']['reference']['flagged_count']['any']} câu.",
        "head": ["Mô hình", "chrF Anh→Việt", "Câu bị đánh dấu", "chrF Việt→Anh", "Câu bị đánh dấu"],
        "rows": rows,
    }
    (ROOT / "web/data/measured.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
