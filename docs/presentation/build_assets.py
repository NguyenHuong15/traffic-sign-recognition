"""Rebuild the slides, quiz and SQL seed from the delivered sources."""

from collections import defaultdict
from html import escape
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[2]


def json_file(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))


def sql_seed():
    classes = json_file("ai/classes.json")
    meanings = json_file("database/sign_meanings.json")
    groups = {"P": ("cam", "Biển cấm"), "W": ("canh-bao", "Biển cảnh báo"), "R": ("hieu-lenh", "Biển hiệu lệnh"),
              "I": ("chi-dan", "Biển chỉ dẫn"), "S": ("bien-phu", "Biển phụ"), "DP": ("het-han-che", "Biển hết hạn chế")}

    def quote(value):
        return "'" + value.replace("'", "''") + "'"

    lines = ["SET NAMES utf8mb4;"]
    for slug, name in groups.values():
        lines.append(f"INSERT IGNORE INTO categories (slug,name) VALUES ({quote(slug)},{quote(name)});")
    for row in classes:
        slug = groups[row["code"].split(".")[0]][0]
        values = [quote(row["code"]), quote(row["yolo_name"]), quote(row["name_vi"]),
                  quote(meanings[row["yolo_name"]]), str(row["class_id"]), "1"]
        lines.append("INSERT IGNORE INTO traffic_signs (category_id,code,yolo_name,name,meaning,class_id,active)"
                     f" SELECT id,{','.join(values)} FROM categories WHERE slug={quote(slug)};")
    (ROOT/"database/seed.sql").write_text("\n".join(lines) + "\n", encoding="utf-8")


def quiz():
    questions = json_file("docs/quiz/questions.json")
    names = {"AI": "ai", "Backend": "backend", "Giao diện": "frontend", "Cơ sở dữ liệu": "database", "Tổng quan": "project"}
    sections = defaultdict(list)
    for number, item in enumerate(questions, 1):
        options = "\n".join(f"- {chr(65+index)}. {option}" for index, option in enumerate(item["options"]))
        sections[item["topic"]].append(f"### Câu {number}. {item['question']}\n\n{options}\n\n"
            f"**Đáp án {chr(65+item['answer'])}.** {item['why']}")
    for speaker, rows in sections.items():
        target = ROOT/"docs"/f"{names[speaker]}-quiz.md"
        target.write_text(f"# {speaker} · Câu hỏi minigame\n\n" + "\n\n".join(rows) + "\n", encoding="utf-8")
    summary = "# Minigame Traffic AI\n\n[Mở bản chơi tương tác](index.html). Bấm chọn đáp án cho mỗi câu để xem giải thích.\n\n"
    summary += "\n\n".join(f"## {speaker}\n\n" + "\n\n".join(rows) for speaker, rows in sections.items())
    (ROOT/"docs/quiz/README.md").write_text(summary + "\n", encoding="utf-8")
    items = []
    for number, item in enumerate(questions, 1):
        options = "".join(f'<button type="button" data-index="{index}">{escape(option)}</button>' for index, option in enumerate(item["options"]))
        items.append(f'<article data-answer="{item["answer"]}"><h2>{number}. {escape(item["question"])}</h2>'
                     f'{options}<p hidden>{escape(item["why"])}</p></article>')
    html = """<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Minigame Traffic AI</title><style>body{font:16px system-ui;background:#eef6f0;color:#17322b;margin:0}
main{max-width:840px;margin:auto;padding:22px}article{background:white;border:1px solid #d2e3da;padding:18px;margin:12px 0;border-radius:10px}
h2{font-size:1.15rem}button{background:#fff;color:#17322b;border:1px solid #8cae9d;border-radius:6px;padding:9px;margin:3px;cursor:pointer}
button.correct{background:#b3ecc9}button.wrong{background:#ffc7c7}p[role=status]{position:sticky;top:0;background:#143b32;color:white;padding:13px}
</style><main><h1>Minigame Traffic AI</h1><p role="status">Điểm 0 / 20</p>"""
    html += "".join(items)
    html += """</main><script>let score=0;for(const card of document.querySelectorAll('article')){
for(const button of card.querySelectorAll('button'))button.addEventListener('click',()=>{
const answer=card.dataset.answer;const correct=button.dataset.index===answer;if(correct)score++;
for(const option of card.querySelectorAll('button')){option.disabled=true;if(option.dataset.index===answer)option.classList.add('correct');}
if(!correct)button.classList.add('wrong');card.querySelector('p').hidden=false;
document.querySelector('[role=status]').textContent='Điểm '+score+' / 20';});}</script></html>"""
    (ROOT/"docs/quiz/index.html").write_text(html, encoding="utf-8")


def slides():
    val = json_file("ai/results/val.json")
    test = json_file("ai/results/test.json")
    speed = json_file("ai/results/benchmark.json")
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.33), Inches(7.5)
    palette = {"ink": RGBColor.from_string("18322C"), "accent": RGBColor.from_string("14745F"),
               "light": RGBColor.from_string("F1F7F1")}

    def slide(title, subtitle, points, image=None):
        page = deck.slides.add_slide(deck.slide_layouts[6])
        page.background.fill.solid()
        page.background.fill.fore_color.rgb = palette["light"]
        text = page.shapes.add_textbox(Inches(.75), Inches(.58), Inches(11.8), Inches(1.55)).text_frame
        first = text.paragraphs[0]
        first.text, first.font.size, first.font.bold, first.font.color.rgb = title, Pt(37), True, palette["ink"]
        sub = text.add_paragraph()
        sub.text, sub.font.size, sub.font.color.rgb = subtitle, Pt(17), palette["accent"]
        text = page.shapes.add_textbox(Inches(.8), Inches(2.1), Inches(6 if image else 11.5), Inches(4.55)).text_frame
        text.word_wrap = True
        for index, point in enumerate(points):
            p = text.paragraphs[0] if not index else text.add_paragraph()
            p.text, p.font.size, p.font.color.rgb, p.space_after = point, Pt(23), palette["ink"], Pt(16)
        if image and (ROOT/image).is_file():
            page.shapes.add_picture(str(ROOT/image), Inches(7.15), Inches(2.25), width=Inches(5.45))

    slide("Traffic AI", "Tổng quan · Hệ thống giao thông thông minh", [
        "Nhận diện và tra cứu biển báo giao thông Việt Nam.",
        "Ba nguồn đầu vào gồm ảnh, video và camera."
    ], "docs/demo/anh-mau.jpg")
    slide("Bài toán và phạm vi", "Tổng quan · ITS / ADAS", [
        "Phát hiện biển, hiển thị hộp và đọc cảnh báo theo tùy chọn.",
        "Speed Assistance là một ví dụ ứng dụng thông tin biển tốc độ.",
        "Đồ án minh họa, người lái vẫn phải chủ động quan sát."
    ])
    slide("Dataset VNTS v8", "AI · 23 lớp, 2.786 ảnh", [
        "Train 1.948 · Validation 559 · Test 279.",
        "Kiểm tra nguồn, nhãn, ảnh gần trùng và gom nhóm trước khi chia.",
        "Tắt lật ngang và dọc vì ý nghĩa hướng của biển."
    ])
    slide("YOLOv8n và đánh giá", "AI · Đo trên các tập tách trước khi huấn luyện", [
        f"Validation mAP50 {val['mAP50']:.3f}, mAP50–95 {val['mAP50-95']:.3f}.",
        f"Test mAP50 {test['mAP50']:.3f}, mAP50–95 {test['mAP50-95']:.3f}.",
        f"Độ trễ ONNX CPU trung bình {speed['mean_ms']:.1f} ms/ảnh theo phép đo cục bộ."
    ], "ai/results/results.png")
    slide("Luồng xử lý", "Backend · HTTP, WebSocket và ONNX", [
        "Ảnh → xác thực tệp → YOLO → JSON và ảnh có khung.",
        "Video → hàng đợi → OpenCV → FFmpeg → MP4.",
        "Camera → JPEG qua WS → bbox → giao diện và giọng nói."
    ])
    slide("Website và thao tác", "Giao diện · React / Vite / Chart.js", [
        "Tải ảnh hoặc video, xem tiến trình và tải kết quả.",
        "Camera gửi từng frame. Khung co giãn theo ảnh hiển thị.",
        "Tra cứu nhóm biển và xem lịch sử theo nguồn."
    ])
    slide("Cơ sở dữ liệu và quyền", "Cơ sở dữ liệu · MySQL, SQLAlchemy và JWT", [
        "User → Detection → DetectionDetail; Category → TrafficSign.",
        "Băm mật khẩu Argon2, JWT có thời hạn và thu hồi khi khóa tài khoản.",
        "Quyền sở hữu áp dụng trên lịch sử và tác vụ video."
    ])
    slide("Demo quản trị và kết luận", "Tổng quan · Phạm vi triển khai", [
        "Thử lọc, sửa danh mục và khóa người dùng thử nghiệm.",
        "Đánh giá còn hạn chế với lớp hiếm, ảnh nhỏ, nhiễu và cảnh thay đổi nhanh.",
        "Mở minigame 20 câu, mỗi phần có 4 câu hỏi."
    ])
    deck.save(ROOT/"docs/presentation/Traffic-AI.pptx")


if __name__ == "__main__":
    sql_seed()
    quiz()
    if (ROOT/"ai/results/test.json").is_file() and (ROOT/"ai/results/benchmark.json").is_file():
        slides()
