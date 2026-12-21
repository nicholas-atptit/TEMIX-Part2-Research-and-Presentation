# TEMIX Part 2 — Lời thuyết trình (tiếng Việt)

Bộ slide: `TEMIX_Part2_Slides.pdf` / `.pptx` — 14 slide, 16:9.
Thời lượng: **khoảng 25 phút** (ước tính 5,100 âm tiết đọc, tức 23–25 phút ở 200–220 âm tiết/phút;
cần tập đọc để kiểm tra). Hỏi đáp: khoảng 20 phút.

Nhãn trên slide: **IMPL** = đã có code và đã đọc lại; **DEMO** = có log, hash hoặc
test chứng minh đã chạy; **LIMIT** = đoạn code sẽ hỏng khi mở rộng;
**SCALE** = thay đổi đề xuất ở mức 1B dòng; **ASSUME** = giả định chưa kiểm chứng.

---

## Slide 1 — Mở đầu (1:25)

Em xin trình bày hai câu hỏi, và trả lời ngắn trước. Với bảng một tỷ bản ghi:
phân vùng theo thời gian, append thay vì sửa, drop partition thay vì xoá từng
dòng, và đo trước khi chọn engine. Với crawling: phân loại mọi lỗi, điều phối
tốc độ request tập trung, giữ raw data, và dừng khi bị từ chối truy cập.

Toàn bộ nội dung đến từ các hệ thống em đã xây dựng và đo đạc: một lakehouse dữ
liệu thị trường theo point-in-time, một collector chạy trực tiếp trên AWS, một
schema SQL Server, một pipeline thu thập tin tức và hai bộ kiểm tra tái lập.

Câu hỏi 1 phụ thuộc vào workload, nên em nêu giả định: bảng fact chủ yếu append,
một tỷ dòng, mỗi dòng 100–300 byte, khoá gồm market, entity, event time và
source, đọc theo entity và thời gian, insert theo lô hằng ngày, hiếm khi sửa hay
xoá, một kho chính kèm một read copy dạng cột, và ingestion exactly-once. Nếu là
tải thuần OLTP hoặc thuần scan thì câu trả lời sẽ khác.

Các nhãn cho biết mức độ đã được chứng minh. Em xin nói rõ ngay: chưa hệ thống
nào ở đây xử lý đến một tỷ dòng.

---

## Slide 2 — Cơ sở bằng chứng (1:55)

Điểm chung: bằng chứng đo được là bất biến, cộng với một control plane nhỏ thay
đổi được. Em đi nhanh theo bảng.

- VSEF lakehouse: khoảng 11.8 triệu dòng trong 403 file, 177 MiB; lần dựng lại
  gần nhất ghi 12.1 triệu dòng trong 121 giây trên một máy, không file lỗi.
- VSEF decay ledger: ledger SQLite đối chiếu chéo 19.9 triệu dòng, kiểm tra đạt
  91/91.
- VNFinLake: từ provider đến S3, P95 là 5.75 giây; thử khoá 10 vòng × 12 tiến
  trình, mỗi vòng đúng một tiến trình thắng.
- MarketLab VN30: SQL Server, backfill chèn 27,317 dòng, bỏ qua 780 dòng không
  đổi, không xung đột, 140 test đạt.
- Pipeline tin tức: 8 provider adapter, 2,825 bản ghi thô còn 2,810 canonical, hai
  provider trả HTTP 403, replay không gọi mạng cho cùng hash.
- Cổng tái lập: H5 đạt 33 test; ICUE quét 21.1 triệu dòng, không vi phạm.

Dòng kết cuối slide là có chủ đích: bảng lưu trữ lớn nhất là 11.8 triệu dòng,
chưa hệ thống nào đạt một tỷ.

## Slide 3 — Kiến trúc tham chiếu (1:45)

Một kho, một control plane, một read model. Nguồn dữ liệu đổ vào staged batch:
Parquet sắp theo khoá, batch id sinh từ content hash. Batch đáp vào partition bất
biến theo thời gian × tenant, dạng cột, mỗi partition một file, chỉ append, không
sửa. Read model đặt bên cạnh, có pruning, chỉ tạo covering index ở nơi cần point
operation. Phần duy nhất thay đổi được là control plane nhỏ có tính transaction:
lease kèm fence tăng đơn điệu, pointer kèm expected generation, idempotency key,
và giữ chỗ rate theo từng nguồn. VNFinLake hiện thực mẫu này bằng DynamoDB
`transact_write_items`, kiểm tra lease, fence, thời hạn và pointer generation
trong một transaction. Manifest và replay ghi số đếm, hash và phiên bản
pipeline, để cùng một đầu vào cố định dựng lại đúng cùng hash.

Vì sao không chỉ dùng "một database": có ba thứ quyết định thiết kế. Việc sửa dữ
liệu rất đắt ở mức 1B; kế hoạch truy vấn trên partition, vì metadata phình ra;
và khoá định danh, vì thiếu một cột là các dòng đụng nhau. Cả ba đã xuất hiện
trong code của em: upsert toàn bảng khi không lọc, 403 partition mỗi cái một
file, và một mã cổ phiếu tồn tại trên hai sàn.

Phần đã hiện thực: staging, conditional write, kiểm tra hash khi đọc lại, lease
và pointer có fencing, Parquet phân vùng, covering index và guard trigger. Phần
đề xuất: phân vùng theo thời gian ở mức 1B, read copy dạng cột, retention bằng
drop partition và keyset pagination. Mọi chi phí ở mức 1B đều là giả định, chưa
đo.

## Slide 4 — Insert (1:45)

Stage, sắp xếp, ghi một lần, và làm cho retry vô hại.

Đã có: file nguồn được gom thành batch Parquet trước khi đụng đến bảng, dòng lỗi
bị loại trước, rồi ghi một lượt; `spark_ingest.py` flush mỗi 250,000 dòng. Đã
chứng minh: các số dựng lại trên slide, và lát 5 thị trường có bản ghi khoá
bằng hash.

Idempotency dựa trên nội dung, không dựa vào may rủi. VNFinLake sinh batch id từ
`sha256(body)` cộng layer, upload với `If-None-Match="*"`, đọc lại object để so
SHA-256, và retry trả về `already_present`. MarketLab làm tương tự trong SQL:
27,317 dòng chèn, 780 không đổi, 0 xung đột trong 208 giây với
`UPDLOCK,HOLDLOCK`; giá trị mâu thuẫn sẽ báo lỗi 51012 hoặc 51015.

Giới hạn em sẽ sửa đầu tiên: upsert không lọc trên VSEF rơi về replace toàn bảng,
tức O(table) cho mỗi batch; staging giữ một frame Python đến 250 nghìn dòng. Chi
phí bảo trì index chưa được đo.

Ở mức 1B: sắp theo tenant, thời gian, entity trước khi ghi, nạp từng partition,
hoãn hoặc drop secondary index khi nạp, dùng bulk load như PostgreSQL COPY hay
SQL Server bulk insert. Điểm nghẽn là index write amplification, WAL, checkpoint,
statistics và định tuyến partition cho từng dòng. Trade-off: index ngay thì đọc
nhanh nhưng mỗi insert phải trả giá; index sau thì nạp nhanh nhưng đọc phải chờ.
Tốc độ nạp ở mức 1B chưa biết: 12.1 triệu dòng trong 121 giây là dựng lại trên
một máy, không phải benchmark.

## Slide 5 — Update (1:50)

Append bản sửa và công bố bằng pointer.

Đã hiện thực: thêm phiên bản thay vì sửa dòng. PIT membership dùng SCD-2,
`effective_from` tính cả, `effective_to` không tính, nên mỗi bản sửa là một
khoảng mới. Từ 2,010 dòng membership ở v5, dựng lại thành 2,670 khoảng ở v7, từ
2,096 sự kiện trích xuất.

Đã hiện thực và chứng minh: kích hoạt nguyên tử. VNFinLake đổi pointer, trong đó
generation được kiểm tra cùng một transaction DynamoDB với chủ lease, fence và
thời hạn, nên writer cũ bị từ chối và lặp lại không có tác dụng. Mười vòng, mỗi
vòng mười hai tiến trình, đúng một tiến trình thắng mỗi vòng, 110 lần bị từ
chối, và chủ cũ không được chấp nhận lần nào.

Sửa đổi idempotent: khoá `record_once` chỉ tạo một lần, không ghi đè; thay đổi
một dự báo đã lưu sẽ báo lỗi. MarketLab cũng vậy: giống thì bỏ qua, khác thì từ
chối, có trigger bất biến.

Giới hạn em sẽ sửa đầu tiên: upsert của VSEF ghi lại toàn bảng khi không lọc theo
symbol hay timeframe, và publish bằng `rmtree` rồi `rename`, không nguyên tử,
trong `spark_ingest.py` dòng 175–180. Tức là O(table) mỗi batch, cộng một khoảng
hở khi crash.

Ở mức 1B có hai hướng: append delta file rồi compact theo lịch, hoặc MERGE theo
tập trong một partition. MERGE ghi lại các file chứa dòng khớp, đúng theo tài
liệu Iceberg, còn row store sẽ để lại dead tuple và vacuum debt. Quy tắc chọn:
sửa hiếm, cần audit thì append và đổi pointer; sửa từng dòng thường xuyên thì
dùng row store với MERGE trong partition và ngân sách vacuum. Phải đo cả hai.

## Slide 6 — Delete (1:55)

Drop partition, không xoá hàng triệu dòng.

Em nói thật trước: chưa hệ thống nào của em drop partition hay bulk delete. VSEF
thay cả bảng; VNFinLake giữ version trên S3 và khôi phục object: 2,563 object,
214 MB, 52.6 giây, trong namespace cô lập, cùng region; MarketLab chặn delete
bằng foreign key và guard trigger. Vì vậy vòng đời partition trên slide này là đề
xuất, em gắn nhãn SCALE chứ không nhận là đã làm.

Ở mức 1B em sẽ làm retention theo partition thời gian. DROP TABLE hoặc DETACH
PARTITION loại cả một giai đoạn nhanh hơn nhiều so với bulk DELETE và không tạo
việc cho vacuum, theo PostgreSQL mục 5.13; SQL Server có thể switch một
partition ra nếu bảng và index được aligned. Trên object store thì xoá hoặc ghi
lại theo prefix; không có vacuum, nhưng phải quản lý file mồ côi và hết hạn
snapshot. Còn xoá theo entity, ví dụ yêu cầu của chủ thể dữ liệu, cần entity
index trên bản raw, curated và backup, kèm quyết định lưu giữ cho từng bản. Đó
là quyết định kiến trúc, không phải một câu truy vấn.

Ba cơ chế, ba kiểu hỏng: drop hay detach mất dữ liệu nếu sai biên; bulk DELETE
ghi WAL cho từng dòng, để lại dead tuple và lan sang mọi bản sao; soft delete
kèm TTL ghi rẻ nhưng mọi truy vấn phải lọc, dung lượng chỉ giải phóng khi purge,
và TTL chạy bất đồng bộ.

Độ mịn của partition cũng là trade-off: PostgreSQL cảnh báo planning time và bộ
nhớ tăng theo số partition. Nên bắt đầu với 12–36 partition thời gian kèm chiều
tenant.

## Slide 7 — Query (1:55)

Ba đường truy cập, ba cơ chế, và sàn giao dịch phải nằm trong khoá.

Đã hiện thực: covering index trong MarketLab, `IX_DailyPrice_Date` và
`IX_IndexMembership_Stock` có cột `INCLUDE`, nên truy vấn được trả lời ngay từ
index. Theo PostgreSQL, các cột đẳng thức đứng đầu giới hạn phạm vi quét (mục
11.3), còn cột `INCLUDE` chỉ là dữ liệu kèm cho index-only scan, không phải khoá
tìm kiếm (mục 11.9). Partition pruning trong VSEF: 403 partition ứng với 403
file theo market, timeframe, symbol; Spark đọc cột phân vùng từ đường dẫn, nên
truy vấn theo ba cột đó chỉ đọc 1 trong 403 file, trung bình 29,285 dòng mỗi
file. Nén dạng cột: 11,802,020 dòng trong 177 MiB, khoảng 15.7 byte mỗi dòng, so
với giả định thô 100–300 byte; SQL Server công bố khoảng 10 lần cho columnstore
với loại bảng này.

Khoá phải có sàn giao dịch. Mã SCC là Semirara trên PSEi và Siam Cement trên
SET50; ngày 5/1/2022 giá đóng cửa là 23.90 và 388.00, và trên 1,023 ngày chung,
giá đóng cửa không lần nào trùng. Với market, symbol, timeframe, datetime và
source trong khoá thì có 0 bản trùng. Có 5,504,966 khoá market–symbol–time chứa
dòng từ hơn một provider; chúng được giữ có chủ đích vì source thuộc khoá.

Ở mức 1B em sẽ thêm: keyset pagination, vì OFFSET lớn vẫn phải tính các dòng bị
bỏ qua (mục 7.6); BRIN trên cột thời gian, nhỏ, tóm tắt theo block range, lossy
nên phải kiểm lại dòng (mục 65.5); một read copy riêng, dạng cột cho scan, row
store chỉ cho point update; và kiểm tra query plan trên truy vấn đã prune.

## Slide 8 — Bottleneck và trade-off (1:50)

Sáu thao tác, sáu điểm nghẽn, đã ghi trên bảng. Em chỉ nói phần nào đã chạy.

Bulk insert: đã dựng lại 12.1 triệu dòng, nhưng chưa đo chi phí index. Point
read: có covering index trong MarketLab, và VSEF chỉ đọc 1 trong 403 file. Range
scan: dữ liệu nén còn khoảng 15.7 byte mỗi dòng. Sửa một dòng: upsert của em hiện
ghi lại toàn bộ, SCD-2 là phương án thay thế. Bulk delete và xoá theo entity:
chưa làm; xoá theo entity cần entity index ngay từ thiết kế.

Trade-off xuyên suốt: conditional write rẻ cho một entity, còn nhiều entity thì
cần transaction, và transaction DynamoDB giới hạn 100 thao tác, 4 MB; cluster
tăng thông lượng scan nhưng point lookup tốn shuffle và update tốn điều phối;
columnar lợi cho scan và nén, row store lợi cho sửa từng điểm.

Năm con số em sẽ đo đầu tiên: tốc độ bulk load, P95 của point lookup, thời gian
range scan, thời gian ghi lại một partition, thời gian xoá một entity. Chưa số
nào được đo ở mức 1B.

## Slide 9 — Phân loại lỗi thu thập (1:40)

Cái bị hỏng là dữ liệu, không chỉ là một status code.

Hai lần thu thập thực tế. Crawl giá, 30 mã, 90 lần thử, không có dòng nào dùng
được; kết quả được báo là khoảng trống từ provider công khai chứ không ghi thành
số 0. Tin tức, 8 provider adapter: 3 adapter trả dữ liệu, SET và Bursa trả HTTP
403, các kênh GDELT cần project trả phí, lỗi chứng chỉ hoặc bị tắt. Pipeline có
chín trạng thái đóng và một network smoke test trước khi quy lỗi cho provider.

Có một chỗ em đã phải sửa cách hiểu của mình. Ba lần chạy trực tiếp cho 3,049,
3,049 và 2,810 dòng. Chênh lệch là do một lỗi IDX tạm thời, mất 239 dòng, được
phân loại `PROVIDER_UNAVAILABLE`. Phần chuẩn hoá không bị lệch: replay từ raw
snapshot cho lại đúng 2,810 dòng và cùng hash.

Ý nghĩa: số đếm trực tiếp là thuộc tính của nguồn tại thời điểm đó; phép biến
đổi phải tất định. Crawler chỉ báo 2,810 mà không kèm bản ghi lỗi thì đã che mất
239 dòng.

## Slide 10 — Rate limit và phục hồi (1:55)

Giãn nhịp cục bộ, điều phối toàn cục, công bố khoảng có thể mất.

Đã hiện thực: bộ tải dữ liệu Việt Nam giới hạn không quá 180 request mỗi phút,
cách nhau ít nhất 0.45 giây, có jitter, retry lỗi rate limit, timeout và kết nối
bằng exponential backoff, và tuân theo thời gian chờ ghi trong thông báo lỗi.
Crawler ASEAN retry lỗi 429, 5xx và lỗi mạng với backoff từ 2 giây.

Limiter cục bộ không phải là giới hạn thật. Một collector thứ hai sẽ vượt qua
nó, nên VNFinLake chuyển việc giữ chỗ vào DynamoDB, điều kiện trên `next_at`,
10.1 giây mỗi nguồn, nên khởi động lại cũng không reset được. Lease và fence:
chủ đã hết hạn không bao giờ publish được, pointer generation được kiểm trong
cùng transaction. Restart: thử ngắt kết nối cho khoảng trống lưu trữ 61.6 giây,
phục hồi end-to-end 111.0 giây, 0 sự kiện trùng; sự kiện bị mất thì chưa đo, em
nêu rõ đây là thiếu sót.

Giới hạn đã công bố: journal chờ ghi nằm trên bộ nhớ tạm của task, code báo
`durable_journal=False`, nghĩa là có khoảng mất thật; 18 alarm đã nối nhưng 0
subscription được xác nhận; drill phục hồi khôi phục 2,563 object, 214 MB, trong
52.6 giây, ở namespace cô lập cùng region, nên chưa phải disaster recovery.

Đề xuất khi mở rộng: hàng đợi theo từng host với concurrency giới hạn, circuit
breaker khi 429 hoặc 5xx lặp lại, tạo backpressure thay vì thêm worker; không
xoay vòng danh tính, key hay IP để né quota, RFC 6585 quy định 429 là quá nhiều
request và có thể kèm Retry-After; và cần durable journal nằm ngoài task trước
khi tuyên bố không mất dữ liệu.

## Slide 11 — Nguồn không đồng nhất và schema (1:50)

Một schema, mỗi nguồn một adapter, và một capability matrix trung thực.

Đã hiện thực: capability matrix theo từng provider thay vì code lạc quan. Nó ghi
độ chính xác của timestamp, từ datetime công bố, epoch giây đến chỉ có ngày; bộ
lọc công ty, bộ lọc ngày, kiểu phân trang, rate limit quan sát được, yêu cầu xác
thực, giấy phép, lý do bị chặn. Không bịa dữ liệu thiếu: bản ghi chỉ có ngày thì
không gán giờ; giá và khối lượng tách riêng, PSE EDGE công bố giá trị giao dịch
nên 39,967 dòng PSEi để volume NULL thay vì bịa số cổ phiếu; múi giờ map theo
từng thị trường; từ sáu cách đặt tên cột trở lên được map về một canonical
schema. Mỗi dòng mang `pipeline_version`, raw payload được giữ cạnh bản chuẩn
hoá, và tập dữ liệu phục vụ được khoá bằng hash file. Drift thì dừng hẳn:
VNFinLake từ chối thay đổi schema, đơn vị hay adjustment, và ghim cấu hình bằng
SHA-256 cùng độ dài byte.

Khi mở rộng: contract test cho mỗi adapter trên fixture đã lưu, fail ở bước
build chứ không phải lúc nạp; raw payload bất biến, địa chỉ hoá được, để đổi
parser thì dựng lại và kiểm tra khác biệt; vùng quarantine cho trang parse lỗi,
null không bao giờ thành 0; và schema registry để cột mới không báo trước sẽ sinh
cảnh báo.

Bài học thực tế: cùng tên cột nhưng khác nghĩa. "Volume" của PSE EDGE là giá trị
giao dịch. Ghi thẳng vào cột volume sẽ bịa ra 39,967 dòng số cổ phiếu vô lý.
NULL kèm chính sách được ghi lại mới là đầu ra đúng.

## Slide 12 — Deduplication và entity resolution (1:55)

Trùng lặp phải audit được; đăng lại không phải là xác nhận; và ticker không phải
là định danh.

Đã hiện thực: định danh tất định, `news_id` là hash của provider, URL, thời điểm
thấy lần đầu và tiêu đề, đã chuyển chữ thường và gộp khoảng trắng; quy tắc dedup
được ghi vào dòng audit. Việc loại bỏ được đếm: 2,825 thô còn 2,810 canonical,
xoá 15 ID hoặc URL trùng, giữ 1,019 cờ trùng tiêu đề để review. Khác nguồn không
phải trùng: khoá của lakehouse có source, 5,504,966 khoá market–symbol–time chứa
dòng từ hơn một provider, trong đó 4,352,334 là nến 1 phút của Việt Nam, và có 0
bản trùng theo khoá đầy đủ. Kiểm tra syndication đánh dấu cùng domain, cùng wire,
cùng tác giả hoặc tiêu đề giống từ 0.92 trở lên là `SAME_ORIGIN` hoặc
`LIKELY_SYNDICATED`, không bao giờ là `INDEPENDENT`. Kết quả: 0 trong 40 sự kiện
đóng băng được xác thực từ kho lưu trữ công khai, vì không cặp nào đạt quy tắc
hai nguồn độc lập; 20 ứng viên chỉ ở mức discovery được giữ lại, không nâng hạng.

Entity resolution từ chối khi chưa chứng minh được: ứng viên entity theo PIT giữ
`UNRESOLVED`, 0 được nâng hạng, khi chỉ có ticker và sàn, vì alias cần provenance
và thời hạn hiệu lực. Va chạm là có thật: SCC là Semirara trên PSEi và Siam
Cement trên SET50, giá đóng cửa khác nhau trên cả 1,023 ngày chung. Khi mở rộng:
blocking key kèm bảng alias có valid_from, valid_to và hash provenance, chỉ tự
động resolve khi alias khớp chính xác và đã chứng minh, còn lại vào hàng đợi
review kèm mã quyết định.

Với crawler điều này quan trọng vì hai bản đăng lại của cùng một thông cáo trông
như hai nguồn xác nhận. Kiểm tra độc lập biến "hai nguồn" thành "một công bố,
hai bản sao".

## Slide 13 — Truy cập, tuân thủ, phục hồi (1:45)

Được phép trước: gặp 403 thì dừng, chỉ giữ cái được phép giữ, và chứng minh được
từng byte.

Đã hiện thực và chứng minh: 403 và 401 là điểm dừng. SET và Bursa được ghi
`ACCESS_RESTRICTED_HTTP_403`; trong code không có vượt login, CAPTCHA, paywall,
TLS hay endpoint ẩn. Về robots: đường dẫn `/search` của một trang bị disallow nên
không được request. Em xin nói rõ là tuân thủ ở đây mang tính thủ tục, em không
viết parser robots.txt, việc kiểm tra được ghi trong báo cáo và không được mô tả
là tự động. Lưu tối thiểu: tiêu đề, thời điểm công bố, URL, metadata có cấu trúc
và hash; không giữ nội dung bài
(`COPYRIGHT_SAFE_METADATA_ONLY_BODY_NOT_RETAINED`), 22 bản ghi Tier-2 ở v1.6.
Mỗi nguồn có hồ sơ quyền đi kèm: cần giấy phép, cần xác thực, giấy phép chưa
xác minh.

Phục hồi dựa trên byte kiểm chứng được: raw data đặt địa chỉ theo nội dung, khoá
sinh từ content hash; SHA-256 của body và bản gzip lưu làm metadata; conditional
PUT; đọc lại bằng HEAD để so kích thước và cả hai hash trước khi xác nhận. Resume
theo bằng chứng: crawl bỏ qua mã đã có file chuẩn hoá với coverage đầy đủ hoặc
một phần, và lần lỗi được ghi theo provider. Giới hạn của quy tắc này là file
thiếu một phần sẽ không được tải lại nếu không overwrite. Replay tất định: từ
snapshot đóng băng, 0 lần gọi mạng, 2,810 dòng, cùng core SHA-256.

Căn cứ: RFC 9309 nêu rõ quy tắc robots không phải là hình thức cấp quyền truy
cập; quyền vẫn đến từ điều khoản của nguồn và hồ sơ quyền bằng văn bản.

## Slide 14 — Kết luận (1:30)

Sáu nguyên tắc, mỗi nguyên tắc có một hệ thống ở trên làm bằng chứng: giữ raw
data bất biến và có hash; khoá phải có market, va chạm SCC cho thấy vì sao; phân
vùng theo thời gian và prune theo path; bản sửa thì append và publish bằng
pointer; phân loại mọi lỗi; và đo trước khi chọn engine.

Những gì em không làm: một bảng mutable vừa point update vừa scan tỷ dòng;
crawler xoay vòng danh tính để né quota; bộ dedup xoá luôn bằng chứng; hay một cờ
"latest" mà ai đọc cũng phải nhớ lọc.

Khai báo: OpenAI Codex và Hermes Agent (DeepSeek) hỗ trợ viết code, tài liệu và
soạn slide; Anthropic Claude Code hỗ trợ rà soát nhất quán, đối chiếu số liệu,
viết lại và hiệu đính, dịch sang tiếng Việt và dàn trang. Em định hướng nghiên
cứu, kiểm tra kết quả và chịu hoàn toàn trách nhiệm. Một script đã kiểm chứng 58
số liệu chính với tài liệu nguồn, cả 58 đều khớp.

Em xin cảm ơn và sẵn sàng nhận câu hỏi.

---

### Phân bổ thời gian

| Slide | Nội dung | Thời lượng | Cộng dồn |
|---|---|---|---|
| 1 | Mở đầu, trả lời ngắn, giả định | 1:25 | 1:25 |
| 2 | Cơ sở bằng chứng | 1:55 | 3:20 |
| 3 | Kiến trúc tham chiếu | 1:45 | 5:05 |
| 4 | Insert | 1:45 | 6:50 |
| 5 | Update | 1:50 | 8:40 |
| 6 | Delete | 1:55 | 10:35 |
| 7 | Query | 1:55 | 12:30 |
| 8 | Bottleneck và trade-off | 1:50 | 14:20 |
| 9 | Phân loại lỗi | 1:40 | 16:00 |
| 10 | Rate limit và phục hồi | 1:55 | 17:55 |
| 11 | Nguồn không đồng nhất | 1:50 | 19:45 |
| 12 | Deduplication và entity | 1:55 | 21:40 |
| 13 | Truy cập, tuân thủ, phục hồi | 1:45 | 23:25 |
| 14 | Kết luận, nguồn, sử dụng AI | 1:30 | **24:55** |

**Nếu quá giờ:** chỉ nói hai hệ thống đầu ở slide 2 (khoảng 30 giây) và bỏ
đoạn "ba cơ chế, ba kiểu hỏng" ở slide 6 (khoảng 25 giây).
**Nếu còn giờ:** giải thích vì sao mỗi con số trong năm số ở slide 8 làm thay đổi
thiết kế (khoảng 40 giây).
