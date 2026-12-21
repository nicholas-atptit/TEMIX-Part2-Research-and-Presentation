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


SLIDES = [
    {"kind": "title"},
    {
        "section": "Tổng quan",
        "title": "Những hệ thống em đã xây dựng và kiểm chứng",
        "rows": [table(
            ["Hệ thống", "Nội dung đã làm", "Kết quả thực thi"],
            [
                ["VSEF lakehouse (nghiên cứu)", "Pipeline OHLCV 5 thị trường trên Spark/Parquet",
                 "[RUN] 11.8M dòng, 253 mã; dựng lại 12.1M dòng trong 121 s"],
                ["VNFinLake (đồ án Cloud)", "Data lake trên AWS: S3, DynamoDB, Step Functions, collector",
                 "[RUN] P95 5.75 s tới S3; đã gỡ tài nguyên ngày 07/12/2026"],
                ["MarketLab VN30 (đồ án CSDL)", "SQL Server 2025: 13 bảng, trigger, stored procedure",
                 "[RUN] 28,097 dòng giá, 0 xung đột, 208 s"],
                ["Pipeline tin tức", "8 provider adapter, canonical schema, replay",
                 "[RUN] 2,825 thô còn 2,810; replay đúng hash"],
                ["Decay ledger", "Ledger SQLite khoá chính xác, upsert theo composite key",
                 "[TEST] 19.9M dòng; 91/91 kiểm tra đạt"],
                ["H5 và ICUE", "Cổng tái lập và kiểm tra leakage",
                 "[TEST] 33 test; 21.1M dòng, 0 vi phạm"],
            ],
            [0.24, 0.37, 0.39], dense=True,
        )],
        "takeaway": "Bảng lớn nhất 11.8M dòng, file lớn nhất 19.9M dòng; chưa chạy 1 tỷ dòng, chưa có SLA production.",
        "source": "Nguồn số liệu: `evidence/PART2_EVIDENCE_BASE_EN.md`.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Thiết kế CSDL: khoá và ràng buộc nằm trong database",
        "rows": [
            table(
                ["Bảng (MarketLab)", "Khoá và ràng buộc", "Quyết định kỹ thuật"],
                [
                    ["`DailyPrice`", "PK (DatasetId, StockId, TradeDate); FK tới `TradingDay`; CHECK OHLC",
                     "Index (DatasetId, TradeDate, StockId) `INCLUDE` Close, Volume"],
                    ["`IndexMembership`", "PK (IndexId, StockId, ValidFrom); trigger chống chồng khoảng",
                     "Lịch sử thành viên theo khoảng hiệu lực"],
                    ["`Stock`", "UNIQUE (MarketId, Ticker)", "Ticker không duy nhất toàn cục"],
                    ["`Prediction`", "PK (RunId, StockId, OriginDate); FK tới `ForecastOrigin`",
                     "Migration tách `TargetDate` để đạt 3NF, từ chối nếu dữ liệu mơ hồ"],
                ],
                [0.20, 0.42, 0.38],
            ),
            items(
                "[IMPL] 13 bảng, 10 guard trigger, 4 secondary index, 4 stored procedure.",
                "[TEST] 44 ca SQL và 16 truy vấn nghiệp vụ đạt; hash 13 bảng không đổi trước và sau.",
            ),
        ],
        "takeaway": "Tính đúng đắn được ép ở tầng database, không phụ thuộc vào việc ứng dụng nhớ kiểm tra.",
        "source": "MarketLab `sql/01`, `02`, `06`; biên bản kiểm thử sản phẩm. Đồ án môn Hệ quản trị CSDL.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Pipeline lakehouse: validate, dedupe, ghi phân vùng, đổi bảng",
        "rows": [
            ("flow", [
                ("Nguồn", "File local, Yahoo, vnstock, PSE; 1,429 file được quét"),
                ("Validate", "Spark: loại OHLCV sai; dedupe theo khoá logic"),
                ("Ghi phân vùng", "Parquet theo market / timeframe / symbol"),
                ("Publish", "Đổi thư mục bảng; manifest cho từng file"),
            ], ("Lần chạy gần nhất",
                "556 file thành công, 873 bỏ qua, 0 lỗi; đọc 18,122,374 dòng, chuẩn hoá 12,100,363 dòng trong 121 s.")),
            items(
                "[RUN] Bảng hiện tại: 11,802,020 dòng, 403 file Parquet, 177 MiB, 253 mã, 5 thị trường.",
                "[IMPL] Schema cố định, mỗi dòng giữ `source`, `ingestion_run_id`, `created_at`, `updated_at`.",
                "[LIMIT] Publish bằng xoá rồi đổi tên thư mục: có khoảng hở nếu crash giữa chừng.",
            ),
        ],
        "takeaway": "Lưu dạng cột còn khoảng 15.7 byte/dòng; partition path giúp chỉ đọc phần cần thiết.",
        "source": "`spark_ingest.py`, `spark_schema.py`; bảng `ingestion_runs`; lakehouse `ohlcv_current`.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Insert: idempotent, chạy lại không tạo bản trùng",
        "rows": [cols(
            (0.52, [head("Đã làm"), items(
                "[RUN] Backfill vào SQL Server: chèn 27,317, giữ nguyên 780, 0 xung đột (956 phiên × 30 mã).",
                "[IMPL] Procedure khoá `UPDLOCK, HOLDLOCK`: trùng giá trị thì bỏ qua, khác giá trị thì báo lỗi.",
                "[IMPL] S3: tên batch từ content hash, ghi với `IfNoneMatch=\"*\"`, kiểm tra SHA-256.",
                "[TEST] Upsert theo composite key, lô 65,536 dòng, đối chiếu 19.9M dòng.",
            )]),
            (0.45, [head("Cải tiến cho 1 tỷ dòng"), items(
                "[NEXT] Bulk load từng partition, sắp theo khoá trước khi nạp.",
                "[NEXT] Tạo secondary index sau khi nạp.",
                "[NEXT] Bỏ cursor theo từng mã trong procedure áp phiên.",
                "[NEXT] Đo tốc độ nạp: 121 s và 208 s không phải benchmark 1B.",
            )]),
        )],
        "takeaway": "Quyết định chính: retry phải an toàn trước, tốc độ nạp tối ưu sau.",
        "source": "MarketLab `sql/06`, báo cáo backfill; VNFinLake `live/archive.py`; báo cáo kiểm tra ledger.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Update và delete: append bản sửa, publish bằng pointer",
        "rows": [cols(
            (0.52, [head("Đã làm"), items(
                "[IMPL] Membership SCD-2: 2,096 sự kiện; bảng khoảng hiệu lực từ 2,010 (v5) lên 2,670 dòng (v7).",
                "[IMPL] Một transaction DynamoDB kiểm tra owner, fence, thời hạn lease và generation của pointer.",
                "[TEST] 10 vòng × 12 tiến trình: mỗi vòng 1 tiến trình giành lease; 0 lần ghi của chủ cũ được nhận.",
                "Phạm vi: bảng tạm cô lập, không gọi Lambda đã triển khai.",
            )]),
            (0.45, [head("Delete: chưa triển khai"), table(
                ["Phương án cho 1B", "Đánh đổi"],
                [
                    ["[NEXT] DROP partition", "Rẻ; sai biên là mất dữ liệu"],
                    ["[NEXT] Bulk DELETE", "WAL, dead tuple, vacuum"],
                    ["[NEXT] Soft delete + purge", "Mọi truy vấn phải lọc"],
                ],
                [0.52, 0.48],
            ), items("[NEXT] Xoá theo entity cần entity index trên raw, curated và backup.")]),
        )],
        "takeaway": "Sửa hiếm và cần audit thì giữ lịch sử; row store phù hợp khi sửa từng dòng thường xuyên.",
        "source": "VNFinLake `pipeline/state.py`, biên bản V5; bảng point-in-time; PostgreSQL §5.13, §24.1.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Query: chọn khoá, index và partition theo cách đọc",
        "rows": [
            cols(
                (0.49, [head("Đã làm"), items(
                    "[IMPL] Covering index cho truy vấn theo phiên, không phải quay lại bảng gốc.",
                    "[IMPL] Partition path market / timeframe / symbol để prune.",
                    "[TEST] 0 nhóm trùng theo (symbol, timeframe, datetime, source) trên 11.8M dòng.",
                )]),
                (0.49, [head("Vấn đề em phát hiện khi rà soát"), items(
                    "`SCC` là Semirara (PSE) và Siam Cement (SET).",
                    "[LIMIT] Khoá dedupe của lakehouse chưa có market; hiện hai mã này khác source nên còn đủ.",
                    "[NEXT] Thêm market vào khoá logic và viết test va chạm ticker.",
                )]),
            ),
            items(
                "[NEXT] Ở 1B: keyset pagination thay `OFFSET` lớn; BRIN theo thời gian; read copy dạng cột cho scan.",
            ),
        ],
        "takeaway": "Trên lát 5 thị trường, bỏ sàn khỏi khoá sẽ làm 1,023 cặp mã-ngày va chạm.",
        "source": "`spark_schema.py`; MarketLab `sql/02`; PostgreSQL §11.9, §7.6, §65.5.",
    },
    {
        "section": "Câu hỏi 1",
        "title": "Bottleneck ở 1 tỷ dòng và kế hoạch đo",
        "rows": [
            table(
                ["Thao tác", "Điểm nghẽn dự kiến", "Đã có", "[NEXT] Cần đo"],
                [
                    ["Bulk insert", "Index write, WAL", "121 s cho 12.1M dòng (một máy)", "Rows/s mỗi partition"],
                    ["Point read", "Hot partition, random I/O", "Covering index", "Latency P95"],
                    ["Range scan", "Planning, bộ nhớ", "403 file, partition path", "Thời gian theo cỡ dải"],
                    ["Sửa dữ liệu", "Bloat, ghi lại file", "Append, pointer", "Chi phí ghi lại 1 partition"],
                    ["Delete", "Vacuum, bản sao", "Chưa làm", "Thời gian xoá 1 entity"],
                ],
                [0.17, 0.26, 0.31, 0.26],
            ),
            para("**Giả định tải:** bảng fact 10⁹ dòng, 100–300 B/dòng, chủ yếu append, đọc theo entity và thời gian. "
                 "Thứ tự mở rộng: partition, read copy dạng cột, rồi mới sharding."),
        ],
        "takeaway": "Em sẽ đo năm con số này trước khi chọn engine hay đầu tư cluster.",
        "source": "Kết quả đo: lakehouse và MarketLab; phần 1 tỷ dòng là phân tích thiết kế.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Crawl thực tế: mỗi loại lỗi cần cách xử lý riêng",
        "rows": [
            table(
                ["Lần chạy", "Kết quả thực tế"],
                [
                    ["Giá PSEi: 30 mã, 90 lần thử", "0 dòng dùng được: 49 rỗng, 30 không map được mã, 11 HTTP 404"],
                    ["Tin tức: 8 provider adapter", "3 có dữ liệu, 2,810 dòng canonical; SET và Bursa trả HTTP 403"],
                    ["Ba lần chạy tin trực tiếp", "3,049 / 3,049 / 2,810: lỗi IDX tạm thời mất 239 dòng, được gắn cờ"],
                    ["Replay từ raw snapshot", "Đúng 2,810 dòng, cùng hash, 0 lần gọi mạng"],
                ],
                [0.32, 0.68],
            ),
            items(
                "[IMPL] Chín mã trạng thái: rỗng, rate-limited, bị chặn, không map được, không sẵn sàng là khác nhau.",
                "[IMPL] Network smoke test trước khi quy lỗi cho provider.",
                "[NEXT] Circuit breaker và hàng đợi theo host khi tăng số nguồn.",
            ),
        ],
        "takeaway": "Một crawl rỗng không được báo là thành công: hệ thống phải nói rõ thiếu gì và vì sao.",
        "source": "Báo cáo crawl EOD; báo cáo provider news v1.1, manifest và capability matrix.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "VNFinLake: thu thập trực tiếp đã vận hành trên AWS",
        "rows": [
            ("flow", [
                ("Nhà cung cấp", "DNSE: websocket và REST, 30 mã VN30"),
                ("Collector", "Micro-batch, journal các batch chưa xác nhận"),
                ("S3", "Raw bất biến theo ngày và giờ, kiểm tra SHA-256"),
                ("Phục vụ", "DynamoDB giữ lease, pointer; API và dashboard"),
            ], ("Phạm vi", "đồ án môn học trên AWS; tài nguyên đã được gỡ ngày 07/12/2026.")),
            items(
                "[RUN] Provider → S3: P95 5.75 s trên 36,586 sự kiện (một phiên chiều, 02/12/2026).",
                "[RUN] 48,620 quan sát ngày; 703,868 nến trong phiên ở sáu khung.",
                "[RUN] EOD theo lịch 04/12: thành công sau 35.2 phút, 30 dòng giá mới, 1,792 bản ghi dự báo.",
                "[LIMIT] Ít lần quan sát, chưa nói được độ tin cậy dài hạn; không có SLA.",
            ),
        ],
        "takeaway": "Em đã triển khai, đo và gỡ hệ thống; đây không phải dịch vụ production đang chạy.",
        "source": "VNFinLake: báo cáo độ trễ V4, nghiệm thu V5, shutdown manifest.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Rate limit và phục hồi: điều phối tập trung, nói rõ phần mất",
        "rows": [cols(
            (0.52, [head("Đã làm và kiểm thử"), items(
                "[IMPL] Giãn request có jitter; exponential backoff.",
                "[IMPL] Giữ chỗ lượt gọi trong DynamoDB, 10.1 s mỗi nguồn, vì limiter cục bộ bị tiến trình thứ hai vượt qua.",
                "[TEST] Ngắt kết nối giả lập: phục hồi 111 s, 0 bản trùng.",
                "[TEST] Restore 2,563 object (214 MB) trong không gian cô lập, tổng 78 s.",
            )]),
            (0.45, [head("Giới hạn và bước tiếp"), items(
                "[LIMIT] Chưa đo số sự kiện bị mất khi ngắt.",
                "[LIMIT] Journal trên bộ nhớ tạm của container.",
                "[LIMIT] 18 alarm, 0 subscriber xác nhận.",
                "[LIMIT] Restore cùng region, không phải DR.",
                "[NEXT] Durable journal, xác nhận cảnh báo, drill khác region.",
            )]),
        )],
        "takeaway": "Không né quota bằng cách xoay danh tính, key hay IP; chạy chậm lại.",
        "source": "`rate_limit.py`, `live/state.py`; biên bản V5; RFC 6585.",
    },
    {
        "section": "Câu hỏi 2",
        "title": "Data governance: schema, trùng lặp, định danh, quyền truy cập",
        "rows": [cols(
            (0.49, [head("Chất lượng dữ liệu"), items(
                "[IMPL] Capability matrix theo provider; ngày không có giờ thì không bịa giờ.",
                "[RUN] Volume PSE EDGE là giá trị giao dịch: 39,967 dòng để NULL.",
                "[RUN] Tin: xoá 15 bản trùng, 1,019 tiêu đề lặp chỉ gắn cờ.",
                "[IMPL] Đăng lại từ cùng wire không tính là nguồn độc lập.",
                "[IMPL] Chỉ có ticker và sàn thì giữ `UNRESOLVED`.",
            )]),
            (0.49, [head("Quyền và kiểm soát"), items(
                "[RUN] Gặp HTTP 403 thì dừng; không vượt login, CAPTCHA, paywall.",
                "[IMPL] Pipeline tin chỉ giữ metadata và hash.",
                "[IMPL] Ghi tình trạng giấy phép theo nguồn; còn nguồn chưa xác minh.",
                "[LIMIT] `robots.txt` kiểm tra thủ công; RFC 9309: không phải sự cho phép.",
                "[NEXT] Contract test cho adapter; schema registry.",
            )]),
        )],
        "takeaway": "Không chứng minh được định danh, độc lập hay quyền dùng thì không gộp, không đếm, không lấy.",
        "source": "`final_data_verification.json`; audit news v1.1–v1.6; `provider_authorization.py`.",
    },
    {
        "section": "Đóng góp và kết luận",
        "title": "Đóng góp nghiên cứu: dữ liệu đúng thời điểm và tái lập được",
        "rows": [table(
            ["Bài toán", "Cách giải quyết", "Kết quả kiểm chứng"],
            [
                ["Survivorship và look-ahead bias", "Dựng lại thành viên chỉ số theo thời điểm; không coi ticker là định danh",
                 "2,670 khoảng hiệu lực (v7); trường hợp chưa rõ giữ `UNRESOLVED`"],
                ["Kết quả có chạy lại được không?", "H5: khoá đầu vào, hai cổng kiểm tra",
                 "33 test đạt; 1,135,876 dòng panel khớp"],
                ["Leakage theo thời gian", "ICUE: temporal guard trên file dự báo",
                 "21,106,094 dòng, 0 vi phạm"],
                ["Bảng số trong báo cáo", "Tính lại từ dự báo đã giao",
                 "2,160 giá trị, sai lệch tối đa 1.11e-16"],
                ["Đối chiếu dữ liệu lớn", "Ledger trên đĩa thay cho dictionary trong RAM",
                 "19.9M và 6.6M dòng; 91/91 đạt"],
            ],
            [0.25, 0.40, 0.35], dense=True,
        ), items("[LIMIT] ICUE kiểm tra lại byte và số từ dự báo đã giao; chưa chạy lại toàn bộ huấn luyện.")],
        "takeaway": "Kỷ luật chung: hash đầu vào, manifest mỗi lần chạy, giữ cả lần chạy thất bại.",
        "source": "H5 `execution_summary.json`; báo cáo xác minh ICUE; báo cáo kiểm tra ledger.",
    },
    {
        "section": "Đóng góp và kết luận",
        "title": "Kết luận và khai báo sử dụng AI",
        "rows": [
            cols(
                (0.49, [head("Em mang được gì"), items(
                    "Thiết kế schema, khoá và ràng buộc.",
                    "Pipeline idempotent, có manifest và replay.",
                    "Lease, fencing, pointer cho publish an toàn.",
                    "Phân loại lỗi và nói rõ giới hạn.",
                )]),
                (0.49, [head("Việc sẽ làm tiếp"), items(
                    "[NEXT] Benchmark năm con số ở slide 8.",
                    "[NEXT] Thêm market vào khoá dedupe.",
                    "[NEXT] Publish nguyên tử cho lakehouse.",
                    "[NEXT] Durable journal và cảnh báo tới người trực.",
                )]),
            ),
            para("**Sử dụng AI.** OpenAI Codex và Hermes Agent (DeepSeek) hỗ trợ viết code, tài liệu và soạn slide. "
                 "Anthropic Claude Code hỗ trợ rà soát, đối chiếu số liệu với nguồn, viết lại, soạn lời thuyết trình, "
                 "dịch sang tiếng Việt và dàn trang. Em định hướng, kiểm tra kết quả và chịu hoàn toàn trách nhiệm."),
        ],
        "takeaway": "Đã làm và kiểm chứng ở mức hàng chục triệu dòng; mức 1 tỷ dòng là kế hoạch có phép đo rõ ràng.",
        "source": "Tài liệu PostgreSQL, Spark, AWS S3, DynamoDB; RFC 9309, RFC 6585. `references/REFERENCES.md`.",
    },
]

TITLE = {
    "title": "Bảng một tỷ dòng và thu thập dữ liệu web",
    "subtitle": "Kinh nghiệm Data Engineering: hệ thống em đã xây dựng, kiểm thử và vận hành",
    "author": f"{AUTHOR} · 21/12/2026",
    "q": [
        ("**Câu hỏi 1.** Một bảng có 1 tỷ bản ghi. Insert, update, delete và query thế nào, và điều gì sẽ nghẽn?",
         "Partition theo thời gian, nạp idempotent, append bản sửa, drop partition, và đo trước khi chọn engine."),
        ("**Câu hỏi 2.** Crawl và scrape dữ liệu khó ở đâu, và giải quyết thế nào?",
         "Phân loại mọi lỗi, điều phối rate limit tập trung, giữ raw data, và dừng khi bị từ chối truy cập."),
    ],
    "assume": ("Phạm vi bằng chứng.",
               "Em đã làm việc ở mức hàng chục triệu dòng trên một máy và một đồ án AWS. Phần 1 tỷ dòng là thiết kế "
               "dựa trên kinh nghiệm đó: bảng fact chủ yếu append, 100–300 B mỗi dòng, đọc theo entity và thời gian."),
    "legend": "Nhãn: [IMPL] đã có code   [TEST] đã kiểm thử   [RUN] đã chạy trên dữ liệu hoặc hạ tầng thật   "
              "[LIMIT] giới hạn   [NEXT] chưa làm",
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
