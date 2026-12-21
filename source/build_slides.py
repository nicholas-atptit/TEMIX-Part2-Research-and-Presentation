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

# Inline markup: [IMPL] [DEMO] [LIMIT] [SCALE] [ASSUME], **bold**, `code`.
TAGS = ("IMPL", "DEMO", "LIMIT", "SCALE", "ASSUME")
TOKEN = re.compile(r"(\[(?:IMPL|DEMO|LIMIT|SCALE|ASSUME)\]|\*\*.+?\*\*|`.+?`)")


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


SLIDES = [
    {"kind": "title"},
    {
        "section": "Bằng chứng",
        "title": "Cơ sở bằng chứng: sáu hệ thống, chưa hệ thống nào đạt 1 tỷ dòng",
        "rows": [table(
            ["Hệ thống", "Tôi đã xây dựng", "Đã đo được"],
            [
                ["VSEF lakehouse", "Data lake thị trường trên Spark/Parquet, có point-in-time membership",
                 "11.8M dòng trong 403 file; dựng lại 12.1M dòng trong 121 s"],
                ["VSEF decay ledger", "Ledger SQLite khoá chính xác, upsert theo composite key",
                 "Đối chiếu chéo 19.9M dòng; 91/91 kiểm tra đạt"],
                ["VNFinLake", "Data lake AWS S3, lease và pointer trên DynamoDB, collector trực tiếp",
                 "Provider-to-S3 P95 5.75 s (36,586 sự kiện); 12 writer, 1 thắng ở 10/10 vòng"],
                ["MarketLab VN30", "SQL Server 2025: 13 bảng, guard trigger, stored procedure",
                 "27,317 dòng chèn, 780 không đổi, 0 xung đột trong 208 s"],
                ["Pipeline tin tức", "8 provider adapter, canonical schema, replay",
                 "2,825 bản ghi thô còn 2,810 canonical; 2 provider trả HTTP 403"],
                ["Cổng H5 và ICUE", "Kiểm tra khả năng tái lập đã khoá",
                 "33 test đạt; quét 21.1M dòng, 0 vi phạm"],
            ],
            [0.18, 0.39, 0.43], dense=True,
        )],
        "takeaway": "Bảng lớn nhất: 11.8M dòng; file lớn nhất: 19.9M dòng. Mọi điều về 1 tỷ dòng là đề xuất thiết kế.",
        "source": "Nguồn của mọi số liệu: `evidence/PART2_EVIDENCE_BASE_EN.md`. Các hệ thống chỉ được đọc.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Kiến trúc: partition bất biến và control plane nhỏ",
        "rows": [
            ("flow", [
                ("Nguồn dữ liệu", "Sàn giao dịch, công bố thông tin, trang lưu trữ, file"),
                ("Staged batch", "Parquet sắp theo khoá; batch ID là content hash"),
                ("Partition bất biến", "Thời gian × tenant, dạng cột; chỉ append, không sửa"),
                ("Read copy", "Quét có pruning; covering index cho point lookup"),
            ], ("Control plane (phần duy nhất thay đổi được)",
                "lease và fence, version pointer, idempotency key, rate limit. Trong VNFinLake, một transaction "
                "DynamoDB kiểm tra lease, fence, thời hạn và pointer.")),
            items(
                "[IMPL] Staged batch, conditional write, đổi pointer có fencing, Parquet phân vùng, covering index.",
                "[SCALE] Phân vùng theo thời gian ở mức 1B, read copy dạng cột, drop partition, keyset pagination.",
                "[ASSUME] Chưa đo chi phí index, planning time, tần suất compaction và chi phí tiền ở mức 1B.",
            ),
        ],
        "takeaway": "Thiết kế được quyết định bởi việc sửa dữ liệu, metadata của partition và cách chọn khoá.",
        "source": "Spark Parquet partition discovery; Apache Iceberg; PostgreSQL §5.13; DynamoDB `TransactWriteItems`.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Insert: stage, sắp xếp, ghi một lần, retry an toàn",
        "rows": [cols(
            (0.49, [head("Đã xây dựng"), items(
                "[DEMO] Dựng lại lake: đọc 18.1M dòng, ghi 12.1M trong 121 s, 0 file lỗi.",
                "[IMPL] Stage ra Parquet; loại dòng lỗi trước khi ghi vào bảng.",
                "[DEMO] Batch ID sinh từ content hash, nên upload lại không làm thay đổi gì.",
                "[DEMO] SQL backfill: bỏ qua 780 dòng không đổi, 0 xung đột.",
                "[LIMIT] Upsert không lọc sẽ ghi lại toàn bộ bảng.",
            )]),
            (0.49, [head("Ở mức 1 tỷ dòng"), items(
                "[SCALE] Sắp theo tenant, thời gian, entity; nạp từng partition.",
                "[SCALE] Dùng bulk load (COPY, bulk insert), không insert từng dòng.",
                "[SCALE] Tạo secondary index sau khi nạp xong.",
                "[ASSUME] Chưa biết tốc độ nạp ở 1B: 121 s là dựng lại trên một máy, không phải benchmark.",
            )]),
        )],
        "takeaway": "Trade-off: giữ index khi nạp (mỗi insert phải trả giá) hay tạo sau (đọc phải chờ).",
        "source": "`spark_ingest.py`; VNFinLake `live/archive.py`; báo cáo backfill MarketLab; log nạp lakehouse.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Update: append bản sửa, rồi chuyển pointer",
        "rows": [cols(
            (0.49, [head("Đã xây dựng"), items(
                "[IMPL] Lịch sử membership theo khoảng hiệu lực (SCD-2): mỗi bản sửa là một khoảng mới.",
                "[DEMO] Đổi pointer nguyên tử: 10 vòng × 12 writer, mỗi vòng một writer thắng; writer cũ bị từ chối.",
                "[IMPL] Bản ghi write-once: giá trị mâu thuẫn sẽ báo lỗi.",
                "[LIMIT] Publish của lake xoá rồi đổi tên: không nguyên tử, có khoảng hở khi crash.",
            )]),
            (0.49, [head("Hai cách ở mức 1 tỷ dòng"), table(
                ["Cách làm", "Chi phí"],
                [
                    ["Append delta file, compact, đổi pointer", "Ghi rẻ; phải lập lịch và giám sát compaction"],
                    ["MERGE trong một partition", "Ghi lại các file bị ảnh hưởng; row store tích tụ vacuum debt"],
                ],
                [0.45, 0.55],
            )]),
        )],
        "takeaway": "Sửa hiếm, cần audit: append và đổi pointer. Sửa từng dòng thường xuyên: row store.",
        "source": "PostgreSQL `MERGE` và §24.1; Apache Iceberg MERGE; VNFinLake `pipeline/state.py`, `pipeline/ledger.py`.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Delete: drop partition thay vì xoá từng dòng",
        "rows": [
            table(
                ["Cơ chế", "Tốc độ và chi phí", "Rủi ro chính"],
                [
                    ["DROP hoặc DETACH partition", "Nhanh hơn nhiều so với bulk DELETE; không cần vacuum",
                     "Mất dữ liệu nếu sai biên"],
                    ["Bulk DELETE", "Ghi log cho từng dòng; để lại dead tuple", "Vacuum debt; lan sang mọi bản sao"],
                    ["Soft delete với TTL", "Ghi rẻ; chỉ giải phóng khi purge", "Mọi truy vấn đọc phải lọc"],
                ],
                [0.28, 0.40, 0.32],
            ),
            items(
                "[LIMIT] Chưa hệ thống nào của tôi drop partition hay bulk delete: đây là thiết kế, không phải kết quả.",
                "[SCALE] Bắt đầu với 12–36 partition thời gian kèm tenant; quá nhiều partition làm planning chậm.",
                "[SCALE] Xoá theo entity cần entity index trên cả bản raw, curated và backup.",
            ),
        ],
        "takeaway": "Retention rẻ khi trùng với khoá phân vùng; xoá theo entity là một bài toán riêng.",
        "source": "PostgreSQL §5.13 và §24.1; SQL Server partitioned tables và aligned indexes.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Query: prune partition và giữ sàn giao dịch trong khoá",
        "rows": [
            cols(
                (0.49, [head("Đã xây dựng"), items(
                    "[IMPL] Partition pruning: truy vấn theo market, timeframe, symbol đọc 1 trong 403 file.",
                    "[IMPL] Covering index với cột `INCLUDE` trên SQL Server.",
                    "[DEMO] Lưu dạng cột: 11.8M dòng trong 177 MiB.",
                    "[DEMO] Không trùng theo (market, symbol, timeframe, time, source).",
                )]),
                (0.49, [head("Ở mức 1 tỷ dòng"), items(
                    "[SCALE] Keyset pagination thay cho `OFFSET` lớn.",
                    "[SCALE] BRIN index theo thời gian để bỏ qua block range.",
                    "[SCALE] Bản sao dạng cột cho scan; row store cho point update.",
                    "[ASSUME] Hỏng trước: quá nhiều partition, hot partition, bộ lọc ngoài partition path.",
                )]),
            ),
            equation(r"\frac{177\ \text{MiB}}{11{,}802{,}020\ \text{dòng}} \approx 15.7\ \text{byte/dòng (đã nén)}"
                     r"\qquad (\text{giả định dữ liệu thô: } 100\text{--}300)",
                     "177 MiB / 11,802,020 dòng ≈ 15.7 byte/dòng (đã nén)   (giả định dữ liệu thô: 100–300)"),
        ],
        "takeaway": "Nếu khoá thiếu sàn giao dịch, 1,023 ngày sẽ trộn hai công ty cùng mã SCC.",
        "source": "PostgreSQL §11.3, §11.9, §7.6, §65.5; Spark Parquet; lakehouse `ohlcv_current`.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Bottleneck, trade-off và những gì chưa đo",
        "rows": [
            table(
                ["Thao tác", "Điểm nghẽn đầu tiên", "Trade-off"],
                [
                    ["Bulk insert", "Index write amplification, WAL, statistics", "Index ngay hay dựng lại sau"],
                    ["Point read", "Hot partition, random I/O, cache miss", "Row store hay columnar"],
                    ["Range scan", "Full scan, planning time, bộ nhớ", "Quét nhanh hay sửa dòng rẻ"],
                    ["Sửa một dòng", "Page split, bloat, index churn", "Sửa tại chỗ hay append rồi compact"],
                    ["Bulk delete", "WAL, vacuum, replica, cửa sổ backup", "Drop partition, DELETE hay TTL"],
                    ["Xoá theo entity", "Không có entity index trên mọi bản sao", "Lưu giữ hay tuân thủ"],
                ],
                [0.20, 0.42, 0.38],
            ),
            para("**Cần đo trước** (chưa đo ở mức 1B): tốc độ bulk load, P95 của point lookup, thời gian range scan, "
                 "thời gian ghi lại một partition, thời gian xoá một entity."),
        ],
        "takeaway": "Cluster tăng thông lượng scan, đổi lại point lookup và cập nhật nhiều entity tốn kém hơn.",
        "source": "Kịch bản: chủ yếu append, đọc theo entity và thời gian, hiếm khi sửa, thỉnh thoảng xoá.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Lỗi thu thập cũng là dữ liệu và phải được phân loại",
        "rows": [
            table(
                ["Lần thu thập thực tế", "Kết quả"],
                [
                    ["Crawl giá: 30 mã, 90 lần thử", "0 dòng dùng được: 49 rỗng, 30 mã không map được, 11 HTTP 404"],
                    ["Tin tức: 8 provider adapter", "3 adapter có dữ liệu, cho 2,810 dòng canonical; SET và Bursa trả HTTP 403"],
                    ["Ba lần chạy tin trực tiếp", "3,049 / 3,049 / 2,810: một lỗi IDX tạm thời làm mất 239 dòng, có gắn cờ"],
                    ["Replay từ raw snapshot", "Đúng 2,810 dòng và cùng hash, 0 lần gọi mạng"],
                ],
                [0.32, 0.68],
            ),
            items(
                "[IMPL] Chín mã trạng thái: rỗng, rate-limited, bị chặn, không map được, không sẵn sàng là các lỗi khác nhau.",
                "[IMPL] Chạy network smoke test trước khi quy lỗi cho provider.",
            ),
        ],
        "takeaway": "Số đếm trực tiếp phản ánh nguồn tại thời điểm đó; phép biến đổi thì phải tái lập được.",
        "source": "Báo cáo crawl EOD; báo cáo provider news v1.1, manifest và capability matrix.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Rate limit và phục hồi: điều phối tập trung, công bố khoảng mất",
        "rows": [cols(
            (0.55, [head("Đã xây dựng"), items(
                "[IMPL] Giãn request có jitter; exponential backoff khi bị rate limit, lỗi server và lỗi mạng.",
                "[DEMO] Tiến trình thứ hai vượt qua được limiter cục bộ, nên lượt gọi được giữ chỗ trong DynamoDB "
                "(10.1 s mỗi nguồn).",
                "[DEMO] Thử ngắt kết nối: phục hồi sau 111 s, 0 bản trùng; chưa đo sự kiện bị mất.",
                "[LIMIT] Journal nằm trên bộ nhớ tạm; 18 alarm chưa có subscriber xác nhận; restore drill trong một region.",
            )]),
            (0.42, [head("Khi mở rộng"), items(
                "[SCALE] Mỗi host một hàng đợi, giới hạn concurrency.",
                "[SCALE] Circuit breaker khi 429 hoặc 5xx lặp lại: chạy chậm lại, không thêm worker.",
                "[SCALE] Cần durable journal trước khi nói không mất dữ liệu.",
                "Không xoay vòng danh tính, key hay IP để né quota.",
            )]),
        )],
        "takeaway": "Rate limiter cục bộ trong một tiến trình không giới hạn được tiến trình thứ hai.",
        "source": "RFC 6585 (429, `Retry-After`); `rate_limit.py`; báo cáo nghiệm thu và hardening của VNFinLake.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Nguồn thay đổi: một schema chung, mỗi nguồn một adapter",
        "rows": [cols(
            (0.49, [head("Đã xây dựng"), items(
                "[IMPL] Capability matrix theo provider: độ chính xác thời gian, bộ lọc, phân trang, đăng nhập, giấy phép.",
                "[IMPL] Không bịa dữ liệu: bản ghi chỉ có ngày thì không gán giờ.",
                "[IMPL] Mỗi dòng giữ raw payload và phiên bản pipeline.",
                "[DEMO] Lệch schema, đơn vị hoặc adjustment thì pipeline dừng.",
            )]),
            (0.49, [head("Khi mở rộng"), items(
                "[SCALE] Contract test cho mỗi adapter trên mẫu đã lưu; fail ở build, không phải khi nạp.",
                "[SCALE] Sau khi đổi parser, dựng lại từ raw và kiểm tra khác biệt.",
                "[SCALE] Cách ly trang không parse được; null không bao giờ thành 0.",
                "[SCALE] Schema registry: cột lạ xuất hiện thì cảnh báo.",
            )]),
        )],
        "takeaway": "“Volume” của PSE EDGE là giá trị giao dịch, không phải số cổ phiếu: 39,967 dòng để NULL.",
        "source": "`spark_schema.py`; `final_data_verification.json`; `PROVIDER_CAPABILITY_MATRIX.csv`.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Trùng lặp và định danh: đăng lại không phải là xác nhận",
        "rows": [cols(
            (0.52, [head("Deduplication"), items(
                "[IMPL] ID tất định từ provider, URL, thời điểm thấy lần đầu và tiêu đề.",
                "[DEMO] Từ 2,825 còn 2,810 dòng: xoá 15 bản trùng; 1,019 tiêu đề lặp chỉ gắn cờ.",
                "[IMPL] Cùng wire, cùng tác giả hoặc tiêu đề giống từ 0.92 thì không tính là độc lập.",
                "[DEMO] 0 trong 40 sự kiện đạt quy tắc hai nguồn độc lập, nên không sự kiện nào được nâng hạng.",
            )]),
            (0.45, [head("Entity resolution"), items(
                "[DEMO] `SCC` là Semirara (PSEi) và Siam Cement (SET50).",
                "[IMPL] Chỉ có ticker và sàn thì giữ `UNRESOLVED`.",
                "[SCALE] Bảng alias có thời hạn hiệu lực và provenance.",
                "[SCALE] Chưa chứng minh được thì đưa vào hàng đợi review.",
            )]),
        )],
        "takeaway": "Không chứng minh được định danh hay tính độc lập thì không gộp và không đếm.",
        "source": "Audit pipeline tin v1–v1.6; point-in-time entity candidates; full ASEAN price lake.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Truy cập và phục hồi: được phép trước, byte kiểm chứng được",
        "rows": [cols(
            (0.49, [head("Truy cập"), items(
                "[DEMO] Gặp HTTP 403 thì dừng: không vượt login, CAPTCHA hay paywall.",
                "[IMPL] Chỉ giữ metadata và hash, không giữ nội dung bài.",
                "[IMPL] Tình trạng giấy phép được ghi theo từng nguồn.",
                "[LIMIT] `robots.txt` được kiểm tra thủ công cho một trang; chưa tự động hoá.",
            )]),
            (0.49, [head("Phục hồi"), items(
                "[IMPL] Raw batch đặt tên theo content hash, kiểm tra khi ghi và khi đọc lại.",
                "[IMPL] Crawl tiếp tục sẽ bỏ qua mã đã có file chuẩn hoá.",
                "[DEMO] Replay offline cho đúng số dòng và hash.",
                "[IMPL] Lần chạy lỗi được giữ lại, không xoá.",
            )]),
        )],
        "takeaway": "Quyền truy cập đến từ điều khoản của nguồn; robots.txt không phải là sự cho phép (RFC 9309).",
        "source": "Audit news v1.6; VNFinLake `live/archive.py`; `asean_eod_crawler.py`.",
    },
    {
        "section": "Kết luận",
        "title": "Kết luận và khai báo sử dụng AI",
        "rows": [
            cols(
                (0.52, [head("Nguyên tắc thiết kế"), items(
                    "Giữ raw data bất biến và có hash.",
                    "Khoá gồm market, entity, thời gian và source.",
                    "Phân vùng theo thời gian; prune theo path.",
                    "Append bản sửa; publish bằng pointer.",
                    "Phân loại mọi lỗi.",
                    "Đo trước khi chọn engine.",
                )]),
                (0.45, [head("Thiết kế tôi không chọn"), items(
                    "Một bảng mutable vừa point update vừa scan tỷ dòng.",
                    "Crawler xoay vòng danh tính để né quota.",
                    "Bộ deduplicate xoá luôn bằng chứng.",
                    "Cờ “latest” mà mọi truy vấn phải nhớ lọc.",
                )]),
            ),
            para("**Sử dụng AI.** OpenAI Codex và Hermes Agent (DeepSeek) hỗ trợ viết code, tài liệu và soạn slide. "
                 "Anthropic Claude Code hỗ trợ rà soát nhất quán, đối chiếu số liệu với tài liệu nguồn, viết lại và "
                 "hiệu đính, dịch sang tiếng Việt và dàn trang. Tôi định hướng nghiên cứu, kiểm tra kết quả và chịu "
                 "hoàn toàn trách nhiệm."),
        ],
        "takeaway": "Chưa có gì được đo ở mức 1 tỷ dòng; năm phép đo ở slide 8 cần làm trước.",
        "source": "Tài liệu PostgreSQL, SQL Server, Spark, Iceberg, AWS S3, DynamoDB; RFC 9309, RFC 6585. Link: `references/REFERENCES.md`.",
    },
]

TITLE = {
    "title": "Bảng một tỷ dòng và thu thập dữ liệu web",
    "subtitle": "Lựa chọn thiết kế, dựa trên bằng chứng từ các hệ thống tôi đã xây dựng và đo đạc",
    "author": f"{AUTHOR} · 21/12/2026",
    "q": [
        ("**Câu hỏi 1.** Một bảng có 1 tỷ bản ghi. Insert, update, delete và query thế nào, và điều gì sẽ nghẽn?",
         "Phân vùng theo thời gian, append thay vì sửa, drop partition thay vì xoá dòng, và đo trước khi chọn engine."),
        ("**Câu hỏi 2.** Crawl và scrape dữ liệu khó ở đâu, và giải quyết thế nào?",
         "Phân loại mọi lỗi, điều phối tốc độ request tập trung, giữ raw data, và dừng khi bị từ chối truy cập."),
    ],
    "assume": ("Giả định tải cho Câu hỏi 1.",
               "Bảng fact chủ yếu append, 10⁹ dòng, mỗi dòng 100–300 B (thô 100–300 GB), khoá gồm market, entity, "
               "event time và source; đọc theo entity và thời gian; insert theo lô hằng ngày, exactly-once; hiếm khi "
               "sửa và xoá; một kho chính kèm một read copy dạng cột."),
    "legend": "Nhãn: [IMPL] đã có code   [DEMO] đã chạy chứng minh   [LIMIT] hỏng khi mở rộng   "
              "[SCALE] đề xuất cho 1B   [ASSUME] chưa kiểm chứng",
}


# -------------------------------------------------------------------- LaTeX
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
\newcommand{\claim}[1]{{\scriptsize\color{muted}[#1]}}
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
        out.append(r"{\footnotesize\itshape Trả lời ngắn: %s\par}\vspace{2.5mm}" % tex(answer))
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
               r"\vspace{1mm}"]
        out += [tex_row(r) for r in slide["rows"]]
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
        size = 15
        height = lines_needed(block[1], w, size) * size * 1.2 / 72
        textbox(slide, x, y + 0.1, w, height, [block[1]], size)
        return height + 0.2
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
        textbox(slide, 0.8, y + 0.36, 11.7, 0.6, [f"Trả lời ngắn: {answer}"], 16, italic=True)
        y += 1.1
    textbox(slide, 0.8, 5.05, 11.7, 0.8, [f"**{t['assume'][0]}** {t['assume'][1]}"], 14)
    textbox(slide, 0.8, 6.55, 11.7, 0.3, [t["legend"]], 13, MUTED)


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
