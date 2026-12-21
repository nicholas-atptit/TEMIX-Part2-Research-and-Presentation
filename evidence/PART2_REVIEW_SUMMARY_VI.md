# TEMIX Phần 2 — Bản tóm tắt tiếng Việt để duyệt trước khi dựng slide

Trạng thái: BẢN CUỐI (đã dựng Beamer 14 trang; xem `presentation/`).
Toàn bộ số liệu được đọc lại (chỉ đọc) từ các kho mã cũ ngày 18/12/2026; không sửa bất kỳ kho nào.
Phần 1 chỉ được sửa bảy điểm lệch do người duyệt nêu; Part 1 `submission/pqos_predictions.csv` giữ nguyên hash
và mọi kết quả thí nghiệm đã kiểm định không đổi.

## 0. Đề bài chính thức

Nguồn: `candidate_brief/README_CANDIDATE.md`

1. Một bảng có 1 tỷ bản ghi. Chèn, cập nhật, xoá và truy vấn hiệu quả thế nào; gặp vấn đề gì ở quy mô đó?
2. Thách thức của thu thập/cào dữ liệu (crawling/scraping) và cách xử lý?
Hình thức: ~25 phút trình bày + ~20 phút Q&A, tối đa 14 slide, nêu giả định và nguồn, demo/code không bắt buộc.

## 1. Các hệ thống thực tế đã xây (kèm bằng chứng đã kiểm)

| Hệ thống | Đã có gì | Năng lực đã kiểm chứng | Quy mô đo được (đã đọc thực tế) |
|---|---|---|---|
| VSEF / H5 | Pipeline membership point-in-time, lakehouse Spark/Parquet, crawler EOD, nạp tin v1–v1.6, runner H5 | Khoảng hiệu lực SCD-2, Parquet phân vùng, chế độ append/replace/upsert, cổng replay tất định | `ohlcv_current`: **11.802.020 dòng / 403 file Parquet / 177 MB**, 253 mã, 5 thị trường, phân vùng `market/timeframe/symbol`; lần chạy gần nhất đọc 18.122.374 dòng, chuẩn hoá 12.100.363, 556 file OK, 873 bỏ qua, 0 lỗi, 121 giây. Lát EOD 5 thị trường: **202.174 dòng**, 170 cặp thị trường–mã, 2021-01-04 → 2026-07-01, có dataset lock băm SHA. |
| VSEF model-decay validator | Sổ ledger SQLite khoá chính xác cho crosswalk seed/collapsed | UPSERT theo khoá ghép (`ON CONFLICT DO UPDATE`), `WITHOUT ROWID`, xử lý theo lô 65.536 dòng, tràn ra đĩa thay vì dict Python | **19.913.544** dòng seed và **6.637.848** dòng collapsed được đối chiếu; 8.036 row group; báo cáo kiểm **91/91 PASS**. |
| VNFinLake | Lake AWS: S3 bronze/silver, DynamoDB state, Step Functions, collector trực tiếp | Ghi có điều kiện (`IfNoneMatch="*"`), đọc lại kiểm SHA-256, lease có fence + thế hệ con trỏ trong một transaction, giữ chỗ rate dùng chung, micro-batch + journal | Provider→S3 **P95 5,75 s** trên 36.586 sự kiện; 48.620 quan sát ngày / 703.868 nến trong phiên; 1.792 bản ghi dự báo (là dự báo, không phải dòng DB); thử khoá 10 vòng × 12 tiến trình → đúng 1 bên thắng mỗi vòng. |
| MarketLab VN30 | SQL Server 2025: 13 bảng, trigger, thủ tục, 4 index phụ, 16 truy vấn nghiệp vụ | PK ghép + index `INCLUDE`, thủ tục upsert idempotent với `UPDLOCK,HOLDLOCK`, trigger bảo toàn bất biến, áp một phiên theo kiểu tất-cả-hoặc-không | Backfill: **27.317 chèn, 780 không đổi, 0 xung đột**, 956 phiên × 30 mã = 28.097 dòng trong **208 s**; 44 ca SQL + 16 truy vấn đạt trên demo; băm 13 bảng trước = sau. |
| Nạp tin v1.1 / v1.6 | 8 adapter nhà cung cấp (5 disclosure + 3 GDELT discovery) + ma trận năng lực + bộ chuẩn hoá tất định | Enum trạng thái đóng, độ chính xác mốc thời gian, alias có nguồn gốc, kiểm "không độc lập", replay tất định | 2.825 thô → 2.810 chuẩn (bỏ 15 trùng ID/URL; 1.019 cờ tiêu đề trùng có kiểm); 3 nguồn trả dữ liệu, 2 nguồn HTTP 403. Ba lần lấy trực tiếp cho 3.049 / 3.049 / 2.810 dòng chuẩn: khác biệt là một lỗi tạm thời theo từng mã của IDX (1.355 → 1.116; −239 dòng), được pipeline phân loại `PROVIDER_UNAVAILABLE` và báo `FAIL_PROVIDER_ACQUISITION_VARIABLE`. Bản thân bước chuẩn hoá là tất định: replay từ snapshot thô cố định, 0 lời gọi mạng, ra đúng 2.810 dòng và cùng SHA-256 lõi. |
| ICUE | Đóng gói tái lập: manifest, kiểm hash, dựng lại số, chốt thời gian | R1 kiểm từng byte, R2 tính lại bảng từ dự báo đã giao, R3 chạy lại toàn bộ ghi rõ KHÔNG thực hiện | Hôm nay băm lại 1.850 file: **0 lệch** (390.994.125 B); chốt thời gian trên 532 file dự báo / **21.106.094 dòng** → 0 vi phạm; dựng lại 2.160 giá trị bảng, sai khác tuyệt đối lớn nhất **1,11e-16**. |

Bằng chứng cho phần hạn chế: phân giải thực thể PIT để dòng ứng viên ở trạng thái `UNRESOLVED` (không suy `security_id` từ ticker, 0 dòng resolved); crawler EOD có 90 lần thử / 0 dòng dùng được cho 30 mã PSEi (49 rỗng, 30 thiếu mapping, 11 lỗi) và báo đúng trạng thái `partial_eod_with_public_provider_gaps`, không âm thầm coi là 0.

Bản bằng chứng tiếng Anh chi tiết: `evidence/PART2_EVIDENCE_BASE_EN.md`.

## 2. Điều các hệ thống hiện tại KHÔNG chứng minh (phải nói trên slide)

- Chưa hệ thống nào xử lý 1 tỷ dòng. Bảng/file lớn nhất: **19.913.544** dòng (`policy_prediction_log_seed_level_v2.parquet`, 166 MB) — xử lý bằng ledger SQLite, không phải DB tỷ dòng. Bảng lakehouse lớn nhất: 11,8 triệu dòng. Không có benchmark so sánh engine; mọi thời gian là đo một máy.
- Không sharding, không Spark nhiều node, không nhân bản liên vùng, không diễn tập PITR ngoài thử nghiệm cô lập. Không đo index/vacuum/compaction ở mức 1 tỷ.
- Lakehouse VSEF: `upsert` rơi về `replace` toàn bảng khi không lọc symbol/timeframe; bước phát hành là `rmtree` rồi `rename` (không atomic, có cửa sổ va chạm). Ledger SQLite chạy `journal_mode=OFF`, `synchronous=OFF` (dữ liệu dùng một lần).
- MarketLab áp phiên bằng con trỏ lặp từng mã (ổn ở 30 mã, không ổn ở 10⁵). Bộ đếm crawler VSEF chỉ một tiến trình.
- Pipeline tin chưa có bộ đọc robots.txt; tuân thủ robots/paywall/ToS là kiểm soát quy trình ghi trong báo cáo. Chuẩn hoá URL mới chỉ gộp khoảng trắng và chữ thường (chưa bỏ tham số tracking).
- Độ phủ không trọn: SET/Bursa 403, GDELT cần project có thanh toán, IDX quá khứ cần licence, PSEi còn thiếu. Cổng recall trượt (0,778 < 0,80) và 0/40 sự kiện đóng băng cứu được từ kho Tier-2 — vì vậy không chạy toàn bộ.

## 3. Trả lời đề xuất — Câu 1: bảng 1 tỷ bản ghi

**Giả định nêu rõ:** bảng fact chủ yếu ghi thêm (~1 tỷ dòng, ~100–300 B/dòng → 100–300 GB trước nén), khoá tự nhiên ≈ (tenant/thị trường, thực thể, thời điểm, nguồn), tải = đọc điểm/khoảng theo thực thể+thời gian, ghi theo lô mỗi ngày, sửa hàng loạt ít khi, xoá theo thực thể thỉnh thoảng; một kho chính + một bản columnar cho phân tích; yêu cầu đúng-một-lần khi nạp. Nêu giả định vì đáp án đổi hoàn toàn nếu là OLTP thuần hay quét thuần.

1. **Insert.** Ghi theo lô, sắp theo khoá cluster trước khi nạp; không chèn từng dòng. Bằng chứng: staging Parquet+Spark dựng lại 12,1 triệu dòng trong ~2 phút; đường bulk SQL Server (27k dòng một transaction); micro-batch với batch ID theo nội dung (`IfNoneMatch="*"`) nên retry không nhân đôi. Ở 1 tỷ: stage → kiểm → nạp từng phân vùng; hoãn/dựng index phụ; dùng `COPY`/bulk; giữ khoá idempotency và từ chối retry xung đột (VNFinLake `record_once`, MarketLab lỗi 51015). Nút cổ chai: khuếch đại ghi index, WAL/checkpoint, autovacuum/thống kê, chi phí định tuyến phân vùng mỗi dòng.
2. **Update.** Ở 1 tỷ, sửa một dòng ngẫu nhiên là kẻ thù (tách trang, phình bảng, xáo index, nợ vacuum). Ưu tiên sửa kiểu append: dòng có phiên bản `valid_from/valid_to` (đã chứng minh bằng khoảng membership SCD-2: 2.010 dòng v5 → 2.670 khoảng v7) hoặc file delta + compaction, phát hành bằng đổi con trỏ atomic (VNFinLake kiểm thế hệ con trỏ cùng transaction với lease). Nếu buộc sửa tại chỗ: `MERGE`/`UPDATE … FROM` theo tập, gói trong một phân vùng; backfill MarketLab cho thấy hành vi idempotent "bằng thì bỏ, khác thì từ chối" mới làm replay an toàn. Tự nhận điểm yếu: "upsert" của lakehouse là viết lại cả bảng khi không lọc — O(bảng) mỗi lô, là thứ phải sửa đầu tiên.
3. **Delete.** `DELETE` hàng triệu dòng để lại trang chết và tốn giờ. Dùng `DROP`/`DETACH` phân vùng (tài liệu PostgreSQL: nhanh hơn nhiều và tránh `VACUUM`), hoặc viết lại phân vùng/file (Iceberg/S3), hoặc TTL trên khoá đã sắp theo thời gian. Soft-delete + job hết hạn chỉ khi bắt buộc lưu vết kiểm toán; yêu cầu xoá theo chủ thể vẫn cần index theo thực thể để tìm mọi bản sao (raw, curated, backup) — xoá tuân thủ là quyết định kiến trúc, không phải câu truy vấn.
4. **Query.** Ba đường truy cập cần ba cơ chế: (a) tỉa phân vùng theo thời gian/tenant; (b) B-tree ghép với cột đẳng thức đứng đầu và cột `INCLUDE` bao phủ (MarketLab `IX_DailyPrice_Date(DatasetId,TradeDate,StockId) INCLUDE(ClosePrice,Volume)` và `IX_IndexMembership_Stock`); (c) lưu columnar cho quét (Parquet/columnstore — lớp nén 10×, loại trừ theo segment/row-group). Bằng chứng: lakehouse trả lời lọc symbol+timeframe+ngày bằng 1 trong 403 file; Spark tỉa phân vùng + thống kê Parquet. Thêm: phân trang keyset thay `OFFSET`, BRIN cho bảng lớn đã tự nhiên sắp theo thời gian (index rất nhỏ, lossy), bảo trì thống kê.
5. **Vấn đề/nút cổ chai theo tải.** Khuếch đại ghi (mỗi index phụ nhân đôi chi phí ghi); thời gian lập kế hoạch và bộ nhớ tăng khi có hàng nghìn phân vùng (tài liệu PostgreSQL cảnh báo); phân vùng nóng do một tenant/một ngày; phình bảng/vacuum, cửa sổ sao lưu và nhân bản; thay đổi DDL; lệch dữ liệu theo khoá thực thể. Đánh đổi phải nói rõ: row-store B-tree (ghi điểm/đọc điểm nhanh, quét đắt) vs columnar (quét nhanh, sửa dòng kém); trạng thái sửa được vs append + compaction; một máy lớn vs phân tán (chi phí shuffle khi tra điểm, phối hợp khi sửa); nhất quán mạnh vs cuối cùng (ghi có điều kiện DynamoDB rẻ cho một thực thể, không rẻ cho bất biến liên thực thể).
6. **Ở 1 tỷ tôi sẽ làm gì (cụ thể, tối thiểu).** Phân vùng theo thời gian (tháng) và tenant; giữ phân vùng gần đây row-store, phân vùng cũ columnar; nạp vào file delta bất biến có hash nội dung, compaction theo lịch; chuyển update/delete sang cột phiên bản + vòng đời phân vùng; một read model cho phân tích; đo trước: tốc độ bulk load, P95 tra điểm, quét khoảng, viết lại một phân vùng, xoá theo thực thể — năm con số quyết định thiết kế.

## 4. Trả lời đề xuất — Câu 2: crawling và scraping

1. **Độ tin cậy khi thu thập.** Mọi lỗi phải được phân loại, không nuốt. Bằng chứng: manifest crawl VSEF phân biệt success / partial / rate_limited / failed / provider_unavailable / runtime_network_blocked / empty / mapping_missing / not_attempted, kèm smoke check mạng để "mất mạng" không bị báo thành "không có dữ liệu". Chỉ retry khi 429/5xx/timeout, backoff hàm mũ và đọc Retry-After (`eod_sources._retry_fetch`, `vsef_data/rate_limit`). Ở quy mô lớn: hàng đợi có biên, pool worker theo host, circuit breaker, báo cáo độ phủ theo nguồn thay vì một chữ "xong".
2. **Rate limit.** Giữ nhịp phía client (180 req/phút, tối thiểu 0,45 s, jitter) và nghe tín hiệu server. Bài học thực tế: limiter trong tiến trình bị collector thứ hai lách; VNFinLake chuyển giữ chỗ vào DynamoDB (`ConditionExpression attribute_not_exists(pk) OR next_at<=:now`, ≥10,1 s mỗi nguồn) để cold start không reset. Tôn trọng 429 (RFC 6585) và lùi lại; không xoay danh tính, không dùng khoá thứ hai để trốn hạn mức.
3. **Nguồn không đồng nhất và thay đổi schema.** Một schema chuẩn + adapter theo nhà cung cấp + ma trận năng lực rõ ràng (có mốc thời gian chính xác không? lọc ngày được không? phân trang kiểu gì? cần auth? cần licence?). Bằng chứng: 8 adapter, 6+ bộ alias cột, múi giờ theo thị trường, `DATE_ONLY` không bị biến thành giờ bịa, volume PSEi để NULL (VALUE ≠ khối lượng cổ phiếu) thay vì tự chế. Chống trôi schema bằng: contract test, schema registry, giữ nguyên payload thô, từ chối khi unit/adjustment/schema đổi (VNFinLake từ chối khi schema/unit/adjustment đổi; VSEF khoá dataset bằng hash), đánh phiên bản pipeline lên từng dòng, và bucket cách ly cho trang không phân tích được.
4. **Trùng lặp và phân giải thực thể.** ID tất định từ nội dung/danh tính (`news_id = sha256(security|source|url|published|headline)`), chuẩn hoá URL/tiêu đề, và kiểm toán phần đã bỏ (2.825 → 2.810, 1.019 cờ tiêu đề) thay vì lặng lẽ khử trùng. Phát lại nguồn (syndication) không được tính là xác nhận độc lập: phép kiểm đánh dấu cùng domain / cùng wire / tiêu đề tương đồng ≥0,92 là `SAME_ORIGIN`/`LIKELY_SYNDICATED` (0/40 sự kiện qua được luật hai nguồn độc lập). Phân giải thực thể phải thận trọng: ticker không phải danh tính — pipeline PIT từ chối nâng ticker thành `security_id` khi thiếu định danh ổn định (0 resolved); bảng 5 thị trường chứng minh vì sao: mã `SCC` vừa là Semirara (PSEi) vừa là Siam Cement (SET50), tạo 1.023 cặp symbol–date đụng nhau khi khoá thiếu sàn. Khoá = tenant/thị trường/sàn + mã + thời gian + nguồn.
5. **Hạn chế truy cập, tuân thủ, đạo đức.** Gặp HTTP 403/401 là dừng, không phải câu đố: SET và Bursa trả 403 và được báo là hạn chế quyền truy cập; Investor.id chặn tự động hoá; Nation Thailand cấm `/search` theo robots nên đường đó không được gọi. Không login, CAPTCHA, phá paywall, bẻ TLS hay gọi endpoint ẩn. RFC 9309 nói rõ robots.txt không phải là uỷ quyền truy cập — quyền vẫn đến từ điều khoản nguồn và một hồ sơ quyền bằng văn bản. Chỉ lưu thứ được phép phân phối (metadata, mốc thời gian, URL, hash — không lưu body), gắn `redistribution_status` cho từng bản ghi, giữ hồ sơ licence/uỷ quyền theo nguồn (VNFinLake `provider_authorization` đánh dấu licence chưa xác minh).
6. **Khôi phục.** Giữ byte thô bất biến: khoá theo nội dung, SHA-256 kiểm lúc ghi và đọc lại, journal batch chờ, resume bằng cách kiểm độ phủ dữ liệu chuẩn hoá đã có, checkpoint theo lô, cờ độ bền trung thực thay vì hứa suông (VNFinLake báo `durable_journal=False` khi journal nằm trên đĩa tạm Fargate), kích hoạt atomic bằng thế hệ con trỏ, và đường replay tất định (tin v1.1 replay từ snapshot cố định, 0 request mạng, ra đúng 2.810 dòng và cùng SHA-256). Giữ lại lần chạy hỏng; không xoá bằng chứng để rerun cho sạch.
7. **Quan sát được.** Thành công/lỗi theo nguồn, lý do lỗi, độ chính xác thời gian, trạng thái phân giải thực thể, lượng trùng đã bỏ và độ phủ là bằng chứng ở mức slide; manifest chạy có phiên bản thư viện, seed, checksum và đối soát số đếm khép vòng (cùng kỷ luật như R1/R2 của ICUE và các cổng H5).

## 5. Dàn slide đề xuất (14 slide, ~25 phút)

| # | Slide | Nội dung | Bằng chứng đưa lên |
|---|---|---|---|
| 1 | Mở đầu | Phần 2, hai câu hỏi, hộp giả định, nguồn/công bố AI | Đề bài |
| 2 | Nền bằng chứng | Sáu hệ thống, sáu năng lực; nói rõ "chưa hệ nào gặp 1 tỷ dòng" | Bảng §1 |
| 3 | Q1 — dạng bài toán | Cấu trúc một dòng, khoá, 3 lớp tải, thứ gì vỡ trước | Giả định |
| 4 | Insert | Lô → sắp → nạp theo phân vùng; idempotency; dựng lại 12,1M trong 121 s | Log lakehouse; backfill MarketLab |
| 5 | Update | Append + phiên bản vs tại chỗ; tự nhận "upsert là viết lại cả bảng" | Khoảng SCD-2; đổi con trỏ |
| 6 | Delete | DROP phân vùng vs DELETE vs TTL; xoá lan qua các bản sao | Tài liệu PostgreSQL; lưu trữ |
| 7 | Query | Ba đường truy cập, index bao phủ, tỉa phân vùng, columnar, keyset | Index MarketLab; tỉa phân vùng Parquet |
| 8 | Nút cổ chai & đánh đổi | Ma trận: điểm vs quét vs bulk; (row vs column, sửa được vs append, một máy vs cụm) | §3.5 |
| 9 | Chốt Q1 | 5 con số benchmark quyết định thiết kế | §3.6 |
| 10 | Q2 — phân loại lỗi | 9 trạng thái; 403/rỗng/thiếu mapping là ba vấn đề khác nhau | Manifest PSEi 90 lần thử |
| 11 | Tin cậy, rate limit, chia sẻ | Retry/backoff, giữ chỗ 10,1 s dùng chung, cửa sổ mất dữ liệu trung thực | VNFinLake; cờ journal |
| 12 | Schema + trùng + thực thể | Ma trận năng lực, chính sách DATE_ONLY/null, kiểm trùng, syndication, đụng mã `SCC` | Kiểm toán tin; phân giải thực thể PIT |
| 13 | Truy cập, tuân thủ, khôi phục | 403 là dừng, robots, chỉ metadata, raw theo nội dung, replay tất định | Báo cáo v1.6; SHA replay |
| 14 | Kết | 6 luật sẽ áp dụng; điều sẽ không xây; nguồn | Kỷ luật ICUE/H5 |

Gợi ý thời lượng: 1,5–2 phút/slide; Q1 = slide 3–9, Q2 = slide 10–13, dư 1 phút.

## 6. Nguồn

Đề bài: `candidate_brief/README_CANDIDATE.md`.
Bằng chứng kho cũ (chỉ đọc): VSEF lakehouse + `data/lakehouse/ingestion_runs_current` + `data/quality/final_data_verification.json` + `paper_outputs/asean_event_recovery_news_v1_1_provider_recovery` + `..._news_v1_6_public_archive_recovery_2021` + `research_data/model_decay/qa/sequential_retraining_v2_validation_report.json` + `pit-h5/reproduced/h5_execution_lan2_20261108/execution_summary.json`; VNFinLake `backend/app/live/{archive,state}.py`, `backend/app/pipeline/{state,ledger}.py`, `docs/V4_LATENCY_REPORT.md`, `docs/V5_ACCEPTANCE_REPORT.md`, `docs/evidence/v5-hardening/*.json`; MarketLab `sql/*.sql`, `docs/BACKFILL_COVERAGE_REPORT.md`; ICUE `SHA256SUMS.csv`, `06_Methodological_Audit/Validation_Reports/*`.
Tài liệu kỹ thuật tham chiếu: PostgreSQL (phân vùng §5.13, BRIN §71.1, COPY, MERGE); SQL Server (partitioned tables, columnstore design guidance); Spark SQL Parquet (partition discovery); Apache Iceberg (scan planning, Spark writes/MERGE); AWS DynamoDB (item CRUD, `TransactWriteItems` 100 thao tác/4 MB); AWS S3 conditional writes (`If-None-Match`); RFC 9309 ("not a form of access authorization"); RFC 6585 (429); Sitemaps protocol.
Công bố sử dụng AI: Các công cụ phát triển được hỗ trợ bởi AI (OpenAI Codex và Hermes Agent, DeepSeek) được sử dụng để hỗ trợ triển khai mã, gỡ lỗi, tái cấu trúc và tài liệu kỹ thuật, nhằm nâng cao hiệu quả phát triển và chất lượng mã. Việc định hình bài toán nghiên cứu, khung phương pháp luận, thiết kế thực nghiệm, các quyết định phân tích, đánh giá mô hình, diễn giải phát hiện và khuyến nghị nghiên cứu do các tác giả chỉ đạo. Mọi phần triển khai có sự hỗ trợ của AI đều được rà soát kỹ thuật, kiểm thử và kiểm chứng thực nghiệm. Các tác giả chịu trách nhiệm hoàn toàn về tính chính trực khoa học, khả năng tái lập và độ chính xác của công trình đã nộp. Mọi con số ở §1 đã được đọc lại từ file được nêu tên hoặc tính lại; một script kiểm tra đã đọc lại 58 con số tiêu đề từ các artifact được nêu tên (58/58 đạt), các con số còn lại được kiểm bằng cách đọc file nguồn tương ứng. Slide 14 mang cùng công bố này.
