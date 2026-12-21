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
 {'rows': [('head', 'Giả định'),
           ('para',
            'Em dùng PostgreSQL. Mỗi nguồn gửi giá theo ngày. Phần lớn dữ liệu là giá mới, đôi khi nguồn sửa '
            'giá cũ.'),
           ('head', 'Cách tổ chức bảng'),
           ('para',
            'Em chia bảng theo tháng. Trong mỗi tháng, bộ ba mã nội bộ, nguồn và ngày giao dịch phải là duy '
            'nhất.')],
  'section': 'Câu 1',
  'source': 'PostgreSQL 17, §5.12 và §11.3. Ví dụ SCC từ VSEF.',
  'takeaway': 'Khi tra giá một tháng, hệ thống có thể bỏ qua các tháng còn lại.',
  'title': 'Bảng một tỷ dòng sẽ được dùng thế nào?'},
 {'rows': [('head', 'Nạp vào bảng tạm'),
           ('para', 'Em dùng COPY để nạp cả tệp, rồi kiểm tra ngày, mã và các dòng trùng ngay trong lô.'),
           ('head', 'Ghi vào bảng chính'),
           ('para',
            'Em thêm các dòng mới theo từng lô. Nếu khóa đã có, em so giá trước khi quyết định bỏ qua hay '
            'kiểm tra lại.')],
  'section': 'Câu 1',
  'source': 'PostgreSQL 17, §14.4, COPY và INSERT. Ví dụ nhập lại tệp từ MarketLab.',
  'takeaway': 'Lô nhỏ dễ chạy lại khi lỗi. Lô quá nhỏ lại tốn nhiều lần gửi và xác nhận.',
  'title': 'Thêm dữ liệu theo lô'},
 {'rows': [('head', 'Tìm dòng cần sửa'),
           ('para',
            'Em lọc theo ngày, mã nội bộ và nguồn. Em chỉ cập nhật khi giá hiện tại khác giá đã xác nhận.'),
           ('head', 'Tránh ghi đè thay đổi của người khác'),
           ('para',
            'Em kiểm tra giá cũ ngay trong lệnh UPDATE. Nếu không có dòng nào khớp, em đọc lại trước khi '
            'sửa.')],
  'section': 'Câu 1',
  'source': 'PostgreSQL 17, UPDATE, §13.2 và §13.3.',
  'takeaway': 'Khi sửa nhiều dòng, em chia nhỏ giao dịch để giảm thời gian giữ khóa.',
  'title': 'Sửa đúng dòng khi nguồn đính chính giá'},
 {'rows': [('head', 'Một số dòng bị sai'),
           ('para',
            'Em dùng DELETE theo khóa. Nếu có nhiều dòng, em chọn từng nhóm khóa để xóa và theo dõi tiến '
            'trình VACUUM.'),
           ('head', 'Cả tháng đã hết hạn lưu trữ'),
           ('para',
            'Em kiểm tra phạm vi và bản lưu, rồi tách phân vùng tháng đó khỏi bảng trước khi xóa hẳn.')],
  'section': 'Câu 1',
  'source': 'PostgreSQL 17, §5.12.2.2 và §24.1.',
  'takeaway': 'Tách cả tháng tránh xóa từng dòng, nhưng vẫn cần chọn lúc ít tranh chấp khóa.',
  'title': 'Xóa vài dòng và xóa cả tháng khác nhau thế nào?'},
 {'rows': [('head', 'Giá của một cổ phiếu từ một nguồn trong một năm'),
           ('para',
            'Em dùng chỉ mục B-tree theo thứ tự mã nội bộ, nguồn, ngày. Hai cột đầu có giá trị cố định, cột '
            'cuối là khoảng ngày.'),
           ('head', 'Giá của cả thị trường trong một ngày'),
           ('para',
            'Em lọc ngày để chọn đúng tháng, rồi thử chỉ mục bắt đầu bằng ngày và so với quét phân vùng.')],
  'section': 'Câu 1',
  'source': 'PostgreSQL 17, §11.3 và §14.1.',
  'takeaway': 'Mỗi chỉ mục làm tăng dung lượng và chi phí ghi. Em chỉ giữ nếu đo được lợi ích.',
  'title': 'Truy vấn nào cần chỉ mục nào?'},
 {'rows': [('head', 'Đọc quá nhiều dữ liệu'),
           ('para',
            'Nếu truy vấn chậm, em xem kế hoạch thực thi để biết đã đọc bao nhiêu dòng và có bỏ qua các '
            'tháng ngoài khoảng cần tìm không.'),
           ('head', 'Nhiều tiến trình cùng ghi'),
           ('para',
            'Em đo thời gian chờ khóa, lượng nhật ký ghi và tốc độ ổ đĩa. Khi tải tăng, em thử giảm số lô '
            'chạy đồng thời.')],
  'section': 'Câu 1',
  'source': 'PostgreSQL 17, §14.1, §27.2 và §28.3.',
  'takeaway': 'Tăng số tiến trình có thể làm cả truy vấn và thao tác ghi chậm hơn.',
  'title': 'Điều gì dễ chậm khi bảng lớn lên?'},
 {'rows': [('head', 'Thử cùng một khối lượng công việc'),
           ('para',
            'Em sẽ so bảng gốc với bảng chia theo tháng, sau đó thử thêm chỉ mục. Mỗi lần đều vừa nạp giá '
            'vừa chạy hai truy vấn mẫu.'),
           ('head', 'Đo cả tốc độ và độ chính xác'),
           ('para',
            'Em đo số dòng ghi mỗi giây, thời gian phản hồi p95 và dung lượng. Sau khi ngắt rồi chạy lại, em '
            'kiểm tra dòng thiếu và trùng.')],
  'section': 'Câu 1',
  'source': 'Thiết kế thử nghiệm đề xuất. PostgreSQL 17, EXPLAIN và pg_stat_statements.',
  'takeaway': 'Đây là kế hoạch thử nghiệm. Em chưa đo hiệu năng trên một tỷ dòng.',
  'title': 'Kiểm tra phương án trên một tỷ dòng'},
 {'rows': [('head', 'Trước khi lấy dữ liệu'),
           ('para',
            'Em kiểm tra điều khoản, robots.txt và quyền truy cập. Nếu nguồn có API phù hợp, em ưu tiên dùng '
            'API.'),
           ('head', 'Khi nguồn giới hạn số yêu cầu'),
           ('para',
            'Em giới hạn tốc độ theo từng nguồn. Gặp HTTP 429, em chờ theo Retry-After nếu có, rồi thử lại '
            'với số lần giới hạn.')],
  'section': 'Câu 2',
  'source': 'RFC 9309, RFC 6585 §4 và RFC 9110 §10.2.3.',
  'takeaway': 'Nếu nguồn từ chối quyền truy cập, em dừng và kiểm tra quyền với bên cung cấp.',
  'title': 'Khi nào cần giảm tốc độ hoặc dừng thu thập?'},
 {'rows': [('head', '49 lượt trả về rỗng và 30 lượt không khớp mã'),
           ('para',
            'Với kết quả rỗng, em sẽ kiểm tra ngày giao dịch và nội dung trả về. Với lỗi mã, em sẽ đối chiếu '
            'cách ghi mã của từng nguồn.'),
           ('head', '11 lượt trả về HTTP 404'),
           ('para', 'Em sẽ kiểm tra lại đường dẫn và xem nguồn còn cung cấp dữ liệu cho mã đó hay không.')],
  'section': 'Câu 2',
  'source': 'VSEF, báo cáo thu thập giá cuối ngày cho 30 mã thuộc PSEi.',
  'takeaway': 'Cả 90 lượt đều không có dòng dùng được. Gọi lại cùng một địa chỉ chưa chắc giúp ích.',
  'title': 'Vì sao 90 lượt lấy giá đều thất bại?'},
 {'rows': [('head', 'Trang tải dữ liệu bằng JavaScript'),
           ('para',
            'Em so nội dung tải về với bảng đang thấy trên trình duyệt. Nếu cần, em dùng API được phép hoặc '
            'chờ bảng tải xong trên trình duyệt.'),
           ('head', 'Trang đổi bố cục'),
           ('para',
            'Em kiểm tra các trường bắt buộc trên trang mẫu. Nếu thiếu mã, ngày hoặc giá, em giữ riêng bản '
            'lỗi để sửa cách đọc.')],
  'section': 'Câu 2',
  'source': 'Tình huống minh họa. Tài liệu Playwright về locators và auto-waiting.',
  'takeaway': 'HTTP 200 chỉ cho biết yêu cầu thành công. Em vẫn cần kiểm tra dữ liệu lấy được.',
  'title': 'Trang vẫn mở được nhưng lại thiếu giá'},
 {'rows': [('head', 'Tránh bỏ sót trang'),
           ('para',
            'Em chỉ lưu mốc tiếp tục sau khi ghi dữ liệu thành công. Khi chạy lại, em kiểm tra trang cuối và '
            'các mã còn thiếu ngày.'),
           ('head', 'Tránh ghi trùng'),
           ('para',
            'Em dùng khóa duy nhất khi ghi giá. Nếu phải đọc lại một trang, em so từng dòng với dữ liệu đã '
            'lưu.')],
  'section': 'Câu 2',
  'source': 'VSEF, cơ chế chạy tiếp của chương trình lấy giá và giới hạn hiện tại.',
  'takeaway': 'Một mã đã có dữ liệu vẫn có thể thiếu một số ngày giao dịch.',
  'title': 'Nếu chương trình dừng giữa chừng thì sao?'},
 {'rows': [('head', 'Hai lần đầu có 3.049 bản ghi mỗi lần'),
           ('para', 'Lần thứ ba chỉ có 2.810 bản ghi. Nhật ký cho thấy nguồn IDX gặp lỗi tạm thời.'),
           ('head', 'Chạy lại từ dữ liệu đã lưu vẫn cho 2.810 bản ghi'),
           ('para',
            'Em sẽ lấy bù phần IDX bị lỗi khi nguồn hoạt động lại, rồi đối chiếu từng bản ghi theo nguồn và '
            'thời gian.')],
  'section': 'Câu 2',
  'source': 'VSEF, báo cáo thu thập tin v1.1, nhật ký IDX và kết quả chạy lại.',
  'takeaway': 'Chạy lại cho cùng kết quả chỉ xác nhận bước xử lý. Dữ liệu đầu vào vẫn có thể thiếu.',
  'title': 'Làm sao phát hiện thiếu 239 bản tin?'},
 {'rows': [('head', 'Bảng một tỷ dòng'),
           ('para',
            'Em nạp theo lô, sửa và xóa theo khóa, tách tháng đã hết hạn và chọn chỉ mục theo truy vấn. Em '
            'sẽ đo khi có cả người đọc và người ghi.'),
           ('head', 'Thu thập dữ liệu web'),
           ('para',
            'Em phân loại lỗi theo nguồn, chỉ thử lại khi phù hợp và đối chiếu phần còn thiếu sau mỗi lần '
            'chạy.'),
           ('para',
            '**Sử dụng AI.** Codex, Hermes Agent, Claude Code và ChatGPT hỗ trợ viết mã, kiểm tra số liệu, '
            'biên tập, dịch và soạn bài trình bày.')],
  'section': 'Kết luận',
  'source': 'Dự án MarketLab và VSEF. Tài liệu PostgreSQL, RFC và Playwright.',
  'takeaway': 'Em đã kiểm tra các ví dụ thu thập dữ liệu. Phương án một tỷ dòng vẫn cần thử nghiệm.',
  'title': 'Hai việc cần kiểm tra trước khi dùng dữ liệu'}]

TITLE = {'assume': ['', ''],
 'author': 'Lương Minh Quân',
 'legend': '',
 'q': [['**Câu 1. Với một tỷ dòng, làm sao thêm, sửa, xóa và truy vấn hiệu quả?**',
        'Em sẽ chia dữ liệu theo tháng, ghi theo lô và đo thời gian chờ khi nhiều người cùng truy cập.'],
       ['**Câu 2. Khi thu thập dữ liệu web, lỗi nào thường gặp và xử lý thế nào?**',
        'Em sẽ phân biệt lỗi truy cập, lỗi đọc trang và dữ liệu thiếu để chọn cách xử lý.']],
 'subtitle': 'Hai bài toán kỹ thuật qua ví dụ giá cổ phiếu và tin tức',
 'title': 'Bảng một tỷ dòng và thu thập dữ liệu web'}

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

