"""Build the Part 2 deck from one content spec.

Writes source/TEMIX_Part2_Slides.tex, compiles it to
presentation/TEMIX_Part2_Slides.pdf, and writes the editable
presentation/TEMIX_Part2_Slides.pptx with speaker notes taken from
supporting/TEMIX_Part2_Speaker_Notes.md.

Style: white background, black text, one navy accent, booktabs tables.

Run from the repository root (needs xelatex on PATH):

    uv run --no-project --with python-pptx==1.0.2 python source/build_slides.py
"""
import math
import pathlib
import re
import shutil
import subprocess
import tempfile

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEX = ROOT / "source" / "TEMIX_Part2_Slides.tex"
PDF = ROOT / "presentation" / "TEMIX_Part2_Slides.pdf"
PPTX = ROOT / "presentation" / "TEMIX_Part2_Slides.pptx"
NOTES = ROOT / "supporting" / "TEMIX_Part2_Speaker_Notes.md"
FOOTER = "Lương Minh Quân · TEMIX Part 2"
AUTHOR = "Lương Minh Quân"

# Inline markup: [IMPL] [TEST] [RUN] [LIMIT] [NEXT], **bold**, `code`.
TAGS = ("IMPL", "TEST", "RUN", "LIMIT", "NEXT")
TOKEN = re.compile(r"(\[(?:IMPL|TEST|RUN|LIMIT|NEXT)\]|\*\*.+?\*\*|`.+?`)")


# ------------------------------------------------------------------ content
def head(text):
    return ("head", text)


def items(*rows):
    return ("list", list(rows))


def table(header, rows, widths, dense=False):
    return ("table", header, rows, widths, dense)


def para(text):
    return ("para", text)


def equation(latex, plain_text):
    return ("eq", latex, plain_text)


def cols(*columns):
    return ("cols", list(columns))


SLIDES = [{'kind': 'title'},
 {'section': 'Quản lý dữ liệu',
  'title': 'Em dùng dữ liệu giá để làm gì?',
  'rows': [('head', 'Nghiên cứu trên 5 thị trường'),
           ('para', 'VSEF tập hợp khoảng 11,8 triệu dòng giá của 253 mã.'),
           ('head', 'Làm việc với từng mã'),
           ('para', 'Trong MarketLab, em lưu giá theo ngày để tra cứu và đối chiếu với dự báo.')],
  'takeaway': 'Làm sao biết một dòng giá thuộc đúng công ty?',
  'source': 'Nguồn số liệu: `evidence/PART2_EVIDENCE_BASE_EN.md`.'},
 {'section': 'Quản lý dữ liệu',
  'title': 'Một mã SCC, hai công ty',
  'rows': [('head', 'Philippines · Sàn PSE'),
           ('para', 'SCC là mã của Semirara.'),
           ('head', 'Thái Lan · Sàn SET'),
           ('para', 'SCC là mã của Siam Cement.')],
  'takeaway': 'Nếu bỏ thông tin sàn, có 1.023 cặp mã và ngày dễ bị nhầm trong mẫu.',
  'source': '`spark_schema.py`; MarketLab `sql/02`; PostgreSQL §11.9, §7.6, §65.5.'},
 {'section': 'Quản lý dữ liệu',
  'title': 'MarketLab phân biệt hai cổ phiếu thế nào?',
  'rows': [('head', 'Khi thêm cổ phiếu'),
           ('para', 'Em dùng cả thị trường và mã giao dịch để xác định cổ phiếu.'),
           ('head', 'Khi lưu giá'),
           ('para', 'Mỗi cổ phiếu có một mã nội bộ. Bảng giá dùng mã này để liên kết với đúng cổ phiếu.')],
  'takeaway': 'Hai công ty cùng mã SCC vẫn có thể có hai lịch sử giá riêng.',
  'source': 'MarketLab `sql/01`, `02`, `06`; biên bản kiểm thử sản phẩm. Đồ án môn Hệ quản trị CSDL.'},
 {'section': 'Quản lý dữ liệu',
  'title': 'Nạp cùng một tệp hai lần thì sao?',
  'rows': [('head', 'Nếu giá giống lần trước'),
           ('para', 'MarketLab bỏ qua dòng đã có để tránh lưu hai lần.'),
           ('head', 'Nếu giá khác lần trước'),
           ('para', 'Hệ thống báo lỗi để em kiểm tra lại trước khi thay đổi dữ liệu.')],
  'takeaway': 'Chạy lại sau sự cố vẫn cần kiểm tra cả giá trị của từng dòng.',
  'source': 'MarketLab `sql/06`, báo cáo backfill; VNFinLake `live/archive.py`; báo cáo kiểm tra ledger.'},
 {'section': 'Quản lý dữ liệu',
  'title': 'Khi danh sách cổ phiếu thay đổi',
  'rows': [('head', 'Câu hỏi khi làm nghiên cứu'),
           ('para', 'Vào ngày em đang phân tích, những mã nào thuộc rổ chỉ số?'),
           ('head', 'Cách em lưu lịch sử'),
           ('para', 'Em lưu khoảng thời gian mỗi mã có mặt trong rổ để tra lại theo ngày.')],
  'takeaway': 'Danh sách hôm nay có thể khác danh sách của năm trước.',
  'source': 'VNFinLake `pipeline/state.py`, biên bản V5; bảng point-in-time; PostgreSQL §5.13, §24.1.'},
 {'section': 'Quản lý dữ liệu',
  'title': 'Nếu bảng giá có một tỷ dòng',
  'rows': [('head', 'Thêm và sửa dữ liệu'),
           ('para',
            'Em sẽ nạp theo lô, kiểm tra dòng trùng và đo xem việc cập nhật có làm các lượt ghi khác phải '
            'chờ.'),
           ('head', 'Xóa và tra cứu'),
           ('para', 'Em sẽ thử chia dữ liệu theo tháng và tạo chỉ mục theo mã, ngày để tra cứu.')],
  'takeaway': 'Đây là phương án em đề xuất. Em chưa chạy thử trên một tỷ dòng.',
  'source': 'Kết quả đo: lakehouse và MarketLab; phần 1 tỷ dòng là phân tích thiết kế.'},
 {'section': 'Quản lý dữ liệu',
  'title': 'Em sẽ thử với những truy vấn nào?',
  'rows': [('head', 'Tra lịch sử một cổ phiếu'),
           ('para', 'Lấy giá của SCC trên sàn SET trong một năm.'),
           ('head', 'So sánh cả thị trường'),
           ('para', 'Lấy giá đóng cửa của tất cả cổ phiếu trên một sàn trong cùng ngày.')],
  'takeaway': 'Em sẽ so thời gian đọc và ghi trước và sau khi thêm chỉ mục.',
  'source': 'Kết quả đo: lakehouse và MarketLab; phần 1 tỷ dòng là phân tích thiết kế.'},
 {'section': 'Thu thập dữ liệu',
  'title': '90 lần lấy giá, không có dòng nào dùng được',
  'rows': [('head', 'Lần thu thập 30 mã thuộc PSEi'),
           ('para', '49 lượt trả về dữ liệu rỗng. 30 lượt không tìm được mã tương ứng ở nguồn.'),
           ('head', '11 lượt còn lại'),
           ('para', 'Máy chủ báo không tìm thấy địa chỉ được yêu cầu, tức lỗi HTTP 404.')],
  'takeaway': 'Mỗi nguyên nhân cần một cách kiểm tra khác nhau.',
  'source': 'Báo cáo crawl EOD; báo cáo provider news v1.1, manifest và capability matrix.'},
 {'section': 'Thu thập dữ liệu',
  'title': 'Vì sao lần sau lại thiếu 239 bản tin?',
  'rows': [('head', 'Hai lần đầu'),
           ('para', 'Mỗi lần em thu được 3.049 bản ghi tin tức.'),
           ('head', 'Lần thứ ba'),
           ('para', 'Em thu được 2.810 bản ghi. Nguồn IDX gặp lỗi tạm thời.')],
  'takeaway': 'Em đánh dấu lần thu thập bị thiếu để tránh hiểu nhầm là thị trường ít tin hơn.',
  'source': 'Báo cáo crawl EOD; báo cáo provider news v1.1, manifest và capability matrix.'},
 {'section': 'Thu thập dữ liệu',
  'title': 'Kiểm tra lại bằng dữ liệu đã lưu',
  'rows': [('head', 'Em giữ lại đầu vào của lần thu thập thứ ba'),
           ('para', 'Sau đó em chạy lại bước xử lý mà không gọi tới trang web.'),
           ('head', 'Kết quả lần chạy lại'),
           ('para', 'Vẫn có 2.810 bản ghi và nội dung đầu ra khớp với lần trước.')],
  'takeaway': 'Chạy lại giúp kiểm tra cách xử lý. 239 bản ghi thiếu vẫn chưa được bổ sung.',
  'source': 'Báo cáo crawl EOD; báo cáo provider news v1.1, manifest và capability matrix.'},
 {'section': 'Thu thập dữ liệu',
  'title': 'Em đã chạy thử trên AWS như thế nào?',
  'rows': [('head', 'Đồ án VNFinLake'),
           ('para', 'Em thu thập dữ liệu của 30 mã VN30 từ DNSE và lưu từng đợt lên Amazon S3.'),
           ('head', 'Một phiên chiều ngày 02/12/2026'),
           ('para', 'Trong 36.586 sự kiện, khoảng 95% mất tối đa 5,75 giây để đi từ nguồn đến S3.')],
  'takeaway': 'Số đo này chỉ phản ánh một phiên giao dịch.',
  'source': 'VNFinLake: báo cáo độ trễ V4, nghiệm thu V5, shutdown manifest.'},
 {'section': 'Thu thập dữ liệu',
  'title': 'Điều gì xảy ra khi mất kết nối?',
  'rows': [('head', 'Cách em kiểm tra'),
           ('para', 'Em giả lập mất kết nối rồi theo dõi thời gian hệ thống hoạt động trở lại.'),
           ('head', 'Kết quả'),
           ('para', 'Sau 111 giây, hệ thống phục hồi. Em không tìm thấy bản ghi trùng trong lần thử này.')],
  'takeaway': 'Em chưa đo được số sự kiện bị mất trong lúc gián đoạn.',
  'source': '`rate_limit.py`, `live/state.py`; biên bản V5; RFC 6585.'},
 {'section': 'Kết luận',
  'title': 'Hai điều em rút ra khi làm dữ liệu',
  'rows': [('head', 'Trước khi gộp hai dòng giá'),
           ('para', 'Em kiểm tra xem chúng có thuộc cùng một cổ phiếu trên cùng thị trường hay không.'),
           ('head', 'Khi số lượng bản tin giảm'),
           ('para', 'Em kiểm tra nguồn nào bị thiếu trước khi đưa ra nhận xét về thị trường.'),
           ('para',
            '**Sử dụng AI.** Codex, Hermes Agent, Claude Code và ChatGPT hỗ trợ viết mã, kiểm tra số liệu, '
            'biên tập, dịch, soạn slide và lời trình bày.')],
  'takeaway': 'Em cần biết mỗi con số đến từ đâu và có thể kiểm tra lại bằng cách nào.',
  'source': 'Ví dụ SCC và báo cáo thu thập tin tức v1.1.'}]

TITLE = {'assume': ['', ''],
 'author': 'Lương Minh Quân',
 'legend': '',
 'q': [['**Quản lý dữ liệu**', 'Hai công ty cùng dùng mã SCC. Làm sao lưu đúng giá của từng công ty?'],
       ['**Thu thập dữ liệu**', 'Một lần chạy thiếu 239 bản tin. Lỗi nằm ở đâu?']],
 'subtitle': 'Từ việc thu thập giá và tin tức đến cách lưu và kiểm tra dữ liệu',
 'title': 'Dữ liệu chứng khoán từ nhiều thị trường'}

def tex_escape(text):
    out = text.replace("\\", r"\textbackslash{}")
    for ch in "&%$#_{}":
        out = out.replace(ch, "\\" + ch)
    out = out.replace("\\textbackslash\\{\\}", r"\textbackslash{}")
    return out.replace("^", r"\textasciicircum{}").replace("~", r"\textasciitilde{}")


def tex(text):
    parts = []
    for piece in TOKEN.split(text):
        if not piece:
            continue
        if piece[0] == "[" and piece[1:-1] in TAGS:
            parts.append(r"\claim{%s}" % piece[1:-1])
        elif piece.startswith("**"):
            parts.append(r"\textbf{%s}" % tex_escape(piece[2:-2]))
        elif piece.startswith("`"):
            parts.append(r"\texttt{%s}" % tex_escape(piece[1:-1]))
        else:
            parts.append(tex_escape(piece))
    return "".join(parts)


def tex_block(block):
    kind = block[0]
    if kind == "head":
        return r"{\small\bfseries %s}\par\vspace{1mm}" % tex(block[1])
    if kind == "list":
        body = "\n".join(r"\item " + tex(row) for row in block[1])
        return "{\\footnotesize\\begin{tight}\n%s\n\\end{tight}}" % body
    if kind == "para":
        return r"\vspace{2mm}{\footnotesize %s\par}" % tex(block[1])
    if kind == "eq":
        return r"\vspace{3mm}{\footnotesize\setlength{\abovedisplayskip}{6pt}\setlength{\belowdisplayskip}{0pt}\[ %s \]}" % block[1]
    _, header, rows, widths, dense = block
    spec = "".join(r">{\raggedright\arraybackslash}p{\dimexpr %.3f\linewidth-2\tabcolsep\relax}" % w for w in widths)
    lines = [(r"{\scriptsize" if dense else r"{\footnotesize") + r"\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{1.2}",
             r"\begin{tabular}{@{}%s@{}}" % spec,
             r"\toprule",
             " & ".join(r"\textbf{%s}" % tex(h) for h in header) + r" \\",
             r"\midrule"]
    lines += [" & ".join(tex(c) for c in row) + r" \\" for row in rows]
    lines.append(r"\bottomrule\end{tabular}\par}\vspace{2mm}")
    return "\n".join(lines)


def tex_flow(boxes, control):
    out = [r"\begin{tikzpicture}[font=\scriptsize,>=Stealth]"]
    for i, (title, text) in enumerate(boxes):
        where = "" if i == 0 else ",right=4.6mm of b%d" % (i - 1)
        out.append(r"\node[draw,line width=0.4pt,text width=30mm,align=left,minimum height=16mm%s] (b%d) "
                   r"{\textbf{%s}\\[1pt]%s};" % (where, i, tex(title), tex(text)))
        if i:
            out.append(r"\draw[->,line width=0.5pt] (b%d) -- (b%d);" % (i - 1, i))
    out.append(r"\end{tikzpicture}\par\vspace{1.5mm}")
    out.append(r"{\scriptsize\textbf{%s:} %s\par}\vspace{1mm}" % (tex(control[0]), tex(control[1])))
    return "\n".join(out)


def tex_row(row):
    if row[0] == "cols":
        out = [r"\begin{columns}[T,onlytextwidth]"]
        for width, blocks in row[1]:
            out.append(r"\begin{column}{%.3f\linewidth}" % width)
            out.extend(tex_block(b) for b in blocks)
            out.append(r"\end{column}")
        out.append(r"\end{columns}")
        return "\n".join(out)
    if row[0] == "flow":
        return tex_flow(row[1], row[2])
    return tex_block(row)


PREAMBLE = r"""% TEMIX Part 2 presentation.
% GENERATED by source/build_slides.py -- edit the content there, not here.
\documentclass[aspectratio=169,10pt]{beamer}
\usepackage{fontspec}
\usepackage{newunicodechar}
\newunicodechar{≥}{\ensuremath{\geq}}
\newunicodechar{≈}{\ensuremath{\approx}}
\newunicodechar{×}{\ensuremath{\times}}
\newunicodechar{·}{\textperiodcentered}
\newunicodechar{⁹}{\textsuperscript{9}}
\newunicodechar{§}{\S}
\usepackage{array}
\usepackage{booktabs}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning}

\definecolor{navy}{HTML}{16324A}
\definecolor{muted}{HTML}{555555}

\usetheme{default}
\setbeamertemplate{navigation symbols}{}
\setbeamercolor{background canvas}{bg=white}
\setbeamercolor{normal text}{fg=black}
\setbeamercolor{structure}{fg=navy}
\setbeamersize{text margin left=7mm,text margin right=7mm}
\setbeamertemplate{frametitle}{%
  \vspace{3mm}%
  {\large\bfseries\color{navy}\insertframetitle}\par\vspace{1mm}%
  {\color{navy}\hrule height 0.5pt}%
}
\setbeamertemplate{footline}{%
  \hbox to\paperwidth{\hskip7mm{\tiny\color{muted}@FOOTER@\quad\insertsection}\hfill
  {\tiny\color{muted}\insertframenumber{} / \inserttotalframenumber}\hskip7mm}\vskip1.6mm%
}
\setbeamertemplate{itemize item}{\color{black}\textbullet}
\setlength{\parindent}{0pt}
\hyphenpenalty=10000 \exhyphenpenalty=10000
\newenvironment{tight}{%
  \setlength{\leftmargini}{3.6mm}%
  \begin{itemize}\setlength{\itemsep}{3pt}\setlength{\parskip}{0pt}\raggedright}{\end{itemize}}
\newcommand{\claim}[1]{\leavevmode{\scriptsize\color{muted}[#1]}}
\hypersetup{pdftitle={TEMIX Part 2 - Bài trình bày nghiên cứu},pdfauthor={@AUTHOR@}}
\begin{document}
"""


def tex_title():
    t = TITLE
    out = [r"\begin{frame}[t]", r"\vspace{7mm}",
           r"{\Large\bfseries\color{navy}%s\par}\vspace{1.5mm}" % tex(t["title"]),
           r"{\small %s\par}\vspace{1mm}" % tex(t["subtitle"]),
           r"{\footnotesize\color{muted}%s\par}\vspace{2mm}" % tex(t["author"]),
           r"{\color{navy}\hrule height 0.5pt}\vspace{3mm}"]
    for question, answer in t["q"]:
        out.append(r"{\footnotesize %s\par}\vspace{0.8mm}" % tex(question))
        out.append(r"{\footnotesize\itshape %s\par}\vspace{2.5mm}" % tex(answer))
    out += [r"{\scriptsize\textbf{%s} %s\par}" % (tex(t["assume"][0]), tex(t["assume"][1])),
            r"\vfill{\scriptsize\color{muted}%s\par}" % tex(t["legend"]).replace("   ", r"\quad "),
            r"\vspace{1mm}", r"\end{frame}"]
    return "\n".join(out)


def build_tex():
    frames = [PREAMBLE.replace("@FOOTER@", tex(FOOTER)).replace("@AUTHOR@", AUTHOR)]
    section = None
    for number, slide in enumerate(SLIDES, 1):
        frames.append("\n%% ---- slide %d" % number)
        if slide.get("kind") == "title":
            frames.append(tex_title())
            continue
        if slide["section"] != section:
            section = slide["section"]
            frames.append(r"\section{%s}" % tex(section))
        out = [r"\begin{frame}[t]",
               r"\frametitle{%s}" % tex(slide["title"]),
               r"\vspace{2mm}"]
        out += [tex_row(r) + r"\vspace{2mm}" for r in slide["rows"]]
        out += [r"\vskip0pt plus 1filll",
                r"\hrule height 0.4pt\vspace{1.5mm}{\footnotesize\bfseries %s\par}" % tex(slide["takeaway"]),
                r"\vspace{1.2mm}{\tiny\color{muted}%s\par}\vspace{0.3mm}" % tex(slide["source"]),
                r"\end{frame}"]
        frames.append("\n".join(out))
    frames.append("\n\\end{document}\n")
    TEX.write_text("\n".join(frames), encoding="utf-8")


def build_pdf():
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["xelatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={tmp}", TEX.name]
        for _ in range(2):
            run = subprocess.run(cmd, cwd=TEX.parent, capture_output=True, text=True, errors="replace")
            if run.returncode:
                raise SystemExit(run.stdout[-3000:])
        log = (pathlib.Path(tmp) / f"{TEX.stem}.log").read_text(encoding="utf-8", errors="replace")
        for line in log.splitlines():
            if line.startswith(("Overfull", "Missing character")):
                print("  ", line)
        shutil.copyfile(pathlib.Path(tmp) / f"{TEX.stem}.pdf", PDF)


# --------------------------------------------------------------------- PPTX
NAVY = RGBColor.from_string("16324A")
MUTED = RGBColor.from_string("555555")
BLACK = RGBColor.from_string("000000")
FONT = "Calibri"
NO_STYLE_TABLE = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"


def plain(text):
    return TOKEN.sub(lambda m: m.group(0).strip("*`"), text)


def lines_needed(text, width_in, size):
    per_line = max(8, int(width_in * 72 / (size * 0.48)))
    return max(1, math.ceil(len(plain(text)) / per_line))


def add_runs(paragraph, text, size, color, bold=False, italic=False):
    for piece in TOKEN.split(text):
        if not piece:
            continue
        run = paragraph.add_run()
        font = run.font
        font.name, font.size, font.bold, font.italic = FONT, Pt(size), bold, italic
        font.color.rgb = color
        if piece[0] == "[" and piece[1:-1] in TAGS:
            run.text = piece
            font.size, font.bold, font.color.rgb = Pt(max(10, size - 4)), False, MUTED
        elif piece.startswith("**"):
            run.text, font.bold = piece[2:-2], True
        elif piece.startswith("`"):
            run.text, font.name = piece[1:-1], "Consolas"
            font.size = Pt(size - 1)
        else:
            run.text = piece


def hanging_bullet(paragraph, size):
    """A real PowerPoint bullet with a hanging indent."""
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set("marL", str(Inches(0.22)))
    pPr.set("indent", str(-Inches(0.22)))
    pPr.append(pPr.makeelement(qn("a:buSzPts"), {"val": str(size * 100)}))
    font = pPr.makeelement(qn("a:buFont"), {"typeface": FONT})
    char = pPr.makeelement(qn("a:buChar"), {"char": "•"})
    pPr.append(font)
    pPr.append(char)


def textbox(slide, x, y, w, h, paragraphs, size, color=BLACK, bold=False, italic=False, after=0,
            align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, bullet=False):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Emu(0)
    for i, text in enumerate(paragraphs):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = align
        p.space_after = Pt(after)
        if bullet:
            hanging_bullet(p, size)
        add_runs(p, text, size, color, bold, italic)
    return shape


def rule(slide, x1, y1, x2, y2, color=BLACK, width=0.75, arrow=False):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width)
    if arrow:
        ln = line.line._get_or_add_ln()
        ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return line


def cell_borders(cell, top, bottom):
    """Horizontal rules only (booktabs). Widths in points; 0 means no line."""
    tcPr = cell._tc.get_or_add_tcPr()
    for index, (tag, width) in enumerate((("a:lnL", 0), ("a:lnR", 0), ("a:lnT", top), ("a:lnB", bottom))):
        line = tcPr.makeelement(qn(tag), {"w": str(Pt(width)), "cmpd": "sng"})
        if width:
            fill = line.makeelement(qn("a:solidFill"), {})
            fill.append(fill.makeelement(qn("a:srgbClr"), {"val": "000000"}))
            line.append(fill)
        else:
            line.append(line.makeelement(qn("a:noFill"), {}))
        tcPr.insert(index, line)


def pptx_table(slide, x, y, w, block, size):
    _, header, rows, widths, dense = block
    size = 15 if dense else size
    data = [header] + rows
    heights = []
    for r, row in enumerate(data):
        lines = max(lines_needed(cell, w * widths[c] - 0.16, size) for c, cell in enumerate(row))
        heights.append(lines * size * 1.2 / 72 + 0.14)
    frame = slide.shapes.add_table(len(data), len(header), Inches(x), Inches(y), Inches(w), Inches(sum(heights)))
    grid = frame.table
    grid.first_row = False
    grid.horz_banding = False
    grid._tbl.tblPr.find(qn("a:tableStyleId")).text = NO_STYLE_TABLE
    for c, share in enumerate(widths):
        grid.columns[c].width = Inches(w * share)
    last = len(data) - 1
    for r, row in enumerate(data):
        grid.rows[r].height = Inches(heights[r])
        for c, value in enumerate(row):
            cell = grid.cell(r, c)
            cell.fill.background()
            cell_borders(cell,
                         top=1.25 if r == 0 else (0.75 if r == 1 else 0),
                         bottom=0.75 if r == 0 else (1.25 if r == last else 0))
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            cell.text_frame.word_wrap = True
            add_runs(p, value, size, BLACK, bold=r == 0)
    return sum(heights)


def pptx_block(slide, block, x, y, w):
    kind = block[0]
    if kind == "head":
        textbox(slide, x, y, w, 0.3, [block[1]], 17, bold=True)
        return 0.42
    if kind == "list":
        size = 17
        total = sum(lines_needed(row, w - 0.25, size) * size * 1.2 / 72 + 8 / 72 for row in block[1])
        textbox(slide, x, y, w, total, block[1], size, after=8, bullet=True)
        return total + 0.12
    if kind == "para":
        size = 19
        height = lines_needed(block[1], w, size) * size * 1.2 / 72
        textbox(slide, x, y + 0.1, w, height, [block[1]], size)
        return height + 0.42
    if kind == "eq":
        textbox(slide, x, y + 0.12, w, 0.35, [block[2]], 16, align=PP_ALIGN.CENTER)
        return 0.55
    return pptx_table(slide, x, y, w, block, 16) + 0.22


def pptx_flow(slide, boxes, control, x, y, w):
    gap = 0.38
    width = (w - gap * (len(boxes) - 1)) / len(boxes)
    for i, (title, text) in enumerate(boxes):
        left = x + i * (width + gap)
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(y), Inches(width), Inches(1.3))
        box.fill.background()
        box.line.color.rgb = BLACK
        box.line.width = Pt(0.75)
        box.shadow.inherit = False
        textbox(slide, left + 0.12, y + 0.1, width - 0.24, 0.3, [title], 15, bold=True)
        textbox(slide, left + 0.12, y + 0.45, width - 0.24, 0.78, [text], 14)
        if i < len(boxes) - 1:
            rule(slide, left + width + 0.03, y + 0.65, left + width + gap - 0.03, y + 0.65, arrow=True)
    textbox(slide, x, y + 1.45, w, 0.55, [f"**{control[0]}:** {control[1]}"], 14)
    return 2.1


def pptx_row(slide, row, y):
    x, w = 0.6, 12.13
    if row[0] == "cols":
        used, left = [], x
        gutter = (1 - sum(c[0] for c in row[1])) * w / max(1, len(row[1]) - 1)
        for share, blocks in row[1]:
            top = y
            for block in blocks:
                top += pptx_block(slide, block, left, top, share * w)
            used.append(top - y)
            left += share * w + gutter
        return max(used)
    if row[0] == "flow":
        return pptx_flow(slide, row[1], row[2], x, y, w)
    return pptx_block(slide, row, x, y, w)


def pptx_footer(slide, number, section=""):
    textbox(slide, 0.6, 7.12, 9.0, 0.22, [f"{FOOTER}    {section}".rstrip()], 9, MUTED)
    textbox(slide, 11.73, 7.12, 1.0, 0.22, [f"{number} / {len(SLIDES)}"], 9, MUTED, align=PP_ALIGN.RIGHT)


def pptx_title(slide):
    t = TITLE
    textbox(slide, 0.8, 0.8, 11.7, 0.6, [t["title"]], 32, NAVY, bold=True)
    textbox(slide, 0.8, 1.55, 11.7, 0.35, [t["subtitle"]], 18)
    textbox(slide, 0.8, 2.0, 11.7, 0.3, [t["author"]], 14, MUTED)
    rule(slide, 0.8, 2.45, 12.53, 2.45, NAVY)
    y = 2.7
    for question, answer in t["q"]:
        textbox(slide, 0.8, y, 11.7, 0.3, [question], 16)
        textbox(slide, 0.8, y + 0.36, 11.7, 0.6, [f"{answer}"], 16, italic=True)
        y += 1.1


def read_notes():
    text = NOTES.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^## Slide (\d+) .*$", text)
    notes = {}
    for number, body in zip(sections[1::2], sections[2::2]):
        body = body.split("\n---")[0].strip()
        paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body)]
        notes[int(number)] = "\n\n".join(p.replace("`", "").replace("**", "") for p in paragraphs)
    if sorted(notes) != list(range(1, len(SLIDES) + 1)):
        raise SystemExit(f"speaker notes must cover slides 1-{len(SLIDES)}, found {sorted(notes)}")
    return notes


def build_pptx():
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.author = AUTHOR
    deck.core_properties.title = "TEMIX Part 2 - Bài trình bày nghiên cứu"
    deck.core_properties.last_modified_by = AUTHOR
    notes = read_notes()
    for number, spec in enumerate(SLIDES, 1):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        if spec.get("kind") == "title":
            pptx_title(slide)
        else:
            textbox(slide, 0.6, 0.45, 12.1, 0.5, [spec["title"]], 26, NAVY, bold=True)
            rule(slide, 0.6, 1.1, 12.73, 1.1, NAVY)
            y = 1.35
            for row in spec["rows"]:
                y += pptx_row(slide, row, y)
            if y > 6.15:
                print(f"   warning: slide {number} content estimated to reach {y:.2f} in")
            rule(slide, 0.6, 6.22, 12.73, 6.22)
            textbox(slide, 0.6, 6.34, 12.1, 0.4, [spec["takeaway"]], 17, bold=True)
            textbox(slide, 0.6, 6.82, 12.1, 0.22, [spec["source"]], 10, MUTED)
        pptx_footer(slide, number, spec.get("section", ""))
        slide.notes_slide.notes_text_frame.text = notes[number]
    deck.save(PPTX)


def main():
    build_tex()
    build_pdf()
    build_pptx()
    print(f"{len(SLIDES)} slides -> {PDF.name}, {PPTX.name}")


if __name__ == "__main__":
    main()

