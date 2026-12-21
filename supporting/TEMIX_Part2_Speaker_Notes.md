# TEMIX Part 2 — Kịch bản thuyết trình (tiếng Việt)

Bộ slide: `TEMIX_Part2_Slides.pdf` / `.pptx` — 14 slide, 16:9.
Lời dẫn để tập trình bày tự nhiên theo 14 slide. Các mốc thời gian là phân bổ dự kiến, cần luyện nói và bấm giờ. Hỏi đáp: khoảng 20 phút.

Nhãn trên slide: **IMPL** = đã có code; **TEST** = đã kiểm thử, có kết quả; **RUN** = đã chạy trên dữ liệu hoặc hạ tầng
thật; **LIMIT** = giới hạn hiện tại; **NEXT** = chưa làm.

---

## Slide 1 — Mở đầu (0:00 – 1:25)

Em chào anh chị, em là Lương Minh Quân. Hôm nay em xin trình bày kinh nghiệm xây dựng hệ thống dữ liệu của mình qua hai câu hỏi: quản lý một bảng dữ liệu rất lớn và những khó khăn khi thu thập dữ liệu từ web.

Em sẽ lấy ví dụ từ những dự án em đã trực tiếp làm: VSEF lakehouse, VNFinLake trên AWS, MarketLab trên SQL Server và pipeline thu thập giá, tin tức. Em cũng có một số bài toán kiểm tra dữ liệu phục vụ nghiên cứu.

Quy mô lớn nhất em đã xử lý là hàng chục triệu dòng. Em chưa trực tiếp chạy một tỷ bản ghi, nên ở phần đó em sẽ trình bày cách tiếp cận dựa trên kinh nghiệm đã có, kèm các điều kiện cần kiểm thử.

Em bắt đầu từ việc thiết kế database, nạp và kiểm tra dữ liệu, sau đó chuyển sang những tình huống em thực sự gặp khi thu thập và vận hành pipeline.

---

## Slide 2 — Các hệ thống đã xây dựng (1:25 – 3:10)

Đầu tiên em giới thiệu ngắn những hệ thống em đã làm để anh chị có hình dung về phạm vi kinh nghiệm của em.

Thứ nhất là VSEF lakehouse, phục vụ nghiên cứu. Đó là pipeline dữ liệu giá của năm thị trường trong khu vực, chạy trên Spark và Parquet. Bảng hiện tại có khoảng mười một phẩy tám triệu dòng với hai trăm năm mươi ba mã.

Thứ hai là VNFinLake, đồ án môn Điện toán đám mây. Đây là data lake trên AWS, dùng S3, DynamoDB, Step Functions và một collector thu thập trực tiếp. Hệ thống đã chạy thật trên AWS; ngày bảy tháng Mười Hai em đã gỡ tài nguyên.

Thứ ba là MarketLab VN30, đồ án môn Hệ quản trị cơ sở dữ liệu, trên SQL Server 2025, với mười ba bảng, trigger và stored procedure.

Ngoài ra em xây dựng pipeline tin tức với 8 provider adapter, một ledger đối chiếu gần 20 triệu dòng và các bước kiểm tra khả năng tái lập nghiên cứu (H5, ICUE).

Bảng lớn nhất trong lakehouse có khoảng 11,8 triệu dòng. File đối chiếu lớn nhất khoảng 19,9 triệu dòng. Em chưa benchmark một tỷ dòng và không có cam kết SLA production.

Em chọn sáu dòng này vì mỗi dòng có một loại bằng chứng khác nhau. Có chỗ là log chạy thật, có chỗ là kết quả kiểm thử, có chỗ là hash của dữ liệu. Khi em nói một con số, em chỉ được vào file hoặc log sinh ra nó. Trong phần sau em sẽ đi theo hai câu hỏi của đề, và kéo ví dụ từ đúng những hệ thống này, thay vì mô tả từng dự án một.

---

## Slide 3 — Thiết kế CSDL (3:10 – 5:15)

Em bắt đầu từ MarketLab, một đồ án cơ sở dữ liệu mà em đã xây dựng trên SQL Server. Phần em tập trung là thiết kế schema sao cho dữ liệu từ các nguồn khác nhau không bị ghi đè lẫn nhau.

Trong MarketLab, bảng giá ngày có khoá chính gồm ba cột: dataset, mã cổ phiếu và ngày giao dịch. Em đưa dataset vào khoá để hai nguồn dữ liệu, hoặc hai phiên bản, không bao giờ ghi đè lẫn nhau. Bảng này có khoá ngoại tới bảng lịch phiên, nên không thể có giá vào một ngày không giao dịch. Nó cũng có ràng buộc kiểm tra: giá phải dương, giá cao phải lớn hơn hoặc bằng giá mở, giá đóng và giá thấp.

Index phụ đảo thứ tự cột, đặt ngày lên trước mã, và kèm thêm giá đóng cùng khối lượng. Nhờ vậy truy vấn lấy toàn thị trường trong một phiên đọc thẳng từ index, không phải quay lại bảng gốc.

Bảng thành viên chỉ số lưu theo khoảng hiệu lực, có trigger chặn hai khoảng chồng nhau. Bảng cổ phiếu chỉ duy nhất theo cặp thị trường và ticker, vì ticker không duy nhất toàn cầu.

Một quyết định em muốn nhấn mạnh là ở bảng dự báo. Ban đầu ngày mục tiêu nằm lặp lại trên từng dòng dự báo. Em tách nó sang một bảng riêng theo lần chạy và ngày gốc, để đạt dạng chuẩn ba. Script migration chạy trong transaction, và nếu phát hiện một ngày gốc có hai ngày mục tiêu khác nhau thì nó từ chối chạy, không tự đoán.

Tổng cộng có mười ba bảng, mười guard trigger, bốn index phụ và bốn stored procedure. Bốn mươi bốn ca kiểm thử SQL và mười sáu truy vấn nghiệp vụ đều đạt.

Em đặt các ràng buộc ở database vì dữ liệu được ghi qua nhiều đường: script import, stored procedure và có thể sửa trực tiếp. Khi có constraint, tất cả các đường ghi đều phải tuân thủ cùng quy tắc. Cách này có thêm chi phí kiểm tra khi ghi, nhưng giúp em phát hiện dữ liệu sai từ sớm.

---

## Slide 4 — Pipeline lakehouse (5:15 – 7:15)

Tiếp theo là pipeline lakehouse của em. Em dùng Spark để xử lý dữ liệu giá từ nhiều thị trường, sau đó lưu thành các file Parquet.

Nguồn gồm file cục bộ và các nhà cung cấp như Yahoo, vnstock và sàn Philippines. Lần chạy gần nhất quét một nghìn bốn trăm hai mươi chín file. Bước kiểm tra dùng Spark để loại các dòng giá không hợp lệ và khử trùng theo khoá logic. Sau đó dữ liệu được ghi ra Parquet, phân vùng theo thị trường, khung thời gian và mã. Cuối cùng bảng mới được đổi vào chỗ bảng cũ, và mỗi file đầu vào có một dòng manifest ghi số dòng đọc, số dòng nhận, số dòng bị loại và lỗi nếu có.

Kết quả của lần chạy đó: năm trăm năm mươi sáu file thành công, tám trăm bảy mươi ba file được bỏ qua, không file nào lỗi. Đọc mười tám phẩy một triệu dòng, chuẩn hoá mười hai phẩy một triệu dòng trong một trăm hai mươi mốt giây trên một máy. Bảng hiện tại chiếm một trăm bảy mươi bảy mebibyte, tức khoảng mười lăm phẩy bảy byte mỗi dòng.

Mỗi dòng đều giữ nguồn, mã lần chạy và thời điểm tạo, cập nhật, nên em truy được một con số đến từ đâu.

Một điểm em phát hiện là bước publish hiện xoá thư mục cũ rồi đổi tên thư mục mới. Nếu tiến trình dừng ở giữa, bảng có thể tạm thời không đọc được. Em chưa sửa điểm này trong lakehouse nên ghi nhận là giới hạn hiện tại.

Có hai quyết định em muốn giải thích. Thứ nhất, em phân vùng theo thị trường, khung thời gian và mã vì đó là cách dữ liệu được đọc: gần như mọi truy vấn đều chỉ định một thị trường và một mã. Mặt trái là số file tăng theo số mã, mỗi file khá nhỏ, trung bình khoảng hai mươi chín nghìn dòng. Ở một tỷ dòng với rất nhiều mã, em sẽ không phân vùng theo từng mã nữa, mà phân vùng theo thời gian và gom mã thành nhóm. Thứ hai, em kiểm tra và loại dòng lỗi trước khi ghi, để bảng chính không bao giờ chứa dữ liệu đã biết là sai.

---

## Slide 5 — Insert (7:15 – 9:20)

Khi insert dữ liệu, vấn đề em đã gặp là job bị chạy lại và có thể tạo bản ghi trùng. Em xử lý bằng khoá ghép và kiểm tra giá trị trước khi ghi.

Ở SQL Server, procedure chèn giá giữ khoá trên dòng cần kiểm tra cho đến khi kết thúc transaction. Nếu khoá đã tồn tại với đúng giá trị đó thì bỏ qua. Nếu khoá tồn tại nhưng giá trị khác thì báo lỗi, trừ khi người gọi cho phép cập nhật một cách rõ ràng. Lần backfill thật đã chèn hai mươi bảy nghìn ba trăm mười bảy dòng, giữ nguyên bảy trăm tám mươi dòng, không có xung đột nào.

Ở S3, tên của mỗi batch được sinh từ hash nội dung, và lệnh ghi có điều kiện chỉ thành công khi object chưa tồn tại. Sau khi ghi, hệ thống kiểm tra lại mã SHA-256 phía server. Retry vì vậy không thể ghi đè.

Với ledger đối chiếu, em gặp bài toán là giữ gần hai mươi triệu khoá trong một dictionary Python thì tốn RAM. Em chuyển sang SQLite trên đĩa, khoá ghép, ghi theo lô sáu mươi lăm nghìn năm trăm ba mươi sáu dòng.

Nếu chuyển sang một tỷ dòng, em sẽ bắt đầu bằng kiểm thử bulk insert theo từng partition và đo chi phí duy trì index. Hiện các số 121 giây và 208 giây là kết quả trong những lần chạy đã có; em chưa có benchmark ở quy mô một tỷ.

Em chưa xác định được cách nạp nhanh nhất cho quy mô đó. Điều em có thể chứng minh hiện tại là pipeline của em có cơ chế kiểm tra bản trùng và xử lý lại dữ liệu khi cần.

---

## Slide 6 — Update và delete (9:20 – 11:35)

Về cập nhật dữ liệu, em lấy ví dụ từ hai phần mình đã làm: lịch sử thành viên chỉ số và cách publish phiên bản dữ liệu trên AWS.

Với dữ liệu thành viên chỉ số, mỗi thay đổi tạo một khoảng hiệu lực mới. Từ hai nghìn không trăm chín mươi sáu sự kiện trích xuất, bảng khoảng hiệu lực tăng từ hai nghìn không trăm mười dòng ở phiên bản năm lên hai nghìn sáu trăm bảy mươi dòng ở phiên bản bảy. Phiên bản cũ vẫn truy vấn được, nên tái lập được kết quả đã chạy trước đó.

Với việc công bố dữ liệu mới trên AWS, em không chép đè mà ghi ra phiên bản mới rồi chuyển một pointer. Khó ở chỗ: một tiến trình đã mất quyền vẫn có thể tưởng mình còn quyền. Nên em gộp trong một transaction DynamoDB: kiểm tra đúng chủ lease, đúng số fence, lease còn hạn, và generation của pointer đúng như mong đợi. Thiếu một điều kiện thì không có gì thay đổi.

Em kiểm thử tranh chấp mười vòng, mỗi vòng mười hai tiến trình, mỗi vòng đúng một tiến trình giành được lease, và không lần ghi nào của chủ cũ được chấp nhận. Em nói rõ: test chạy trên bảng tạm cô lập, không gọi hàm Lambda đã triển khai.

Riêng delete ở quy mô lớn, em chưa trực tiếp triển khai. Với dữ liệu lưu theo thời gian, một hướng em sẽ xem xét là xoá partition khi đúng phạm vi retention; xoá từng dòng thì phải tính chi phí log và dọn dữ liệu. Em chưa có số đo để khẳng định phương án nào tốt nhất.

Điểm em rút ra từ hệ thống đã làm là lưu lịch sử rất hữu ích cho nghiên cứu. Khi truy vấn, em phải lọc đúng khoảng hiệu lực để không đếm nhiều phiên bản của cùng một mã.

---

## Slide 7 — Query (11:35 – 13:30)

Về truy vấn, em chọn khoá và index dựa trên cách dữ liệu thực tế được sử dụng. Với MarketLab, truy vấn thường theo ngày giao dịch. Với lakehouse, em thường đọc theo thị trường, mã và khoảng thời gian.

Với truy vấn theo phiên, em dùng covering index. Với dữ liệu lịch sử, partition path theo thị trường, khung thời gian và mã cho phép Spark bỏ qua phần không liên quan. Em kiểm tra trên toàn bộ mười một phẩy tám triệu dòng và không có nhóm nào trùng theo khoá logic.

Bên phải là một vấn đề em phát hiện khi rà soát lại code. Ticker SCC là Semirara ở Philippines, và cũng là Siam Cement ở Thái Lan. Khoá khử trùng của lakehouse hiện gồm mã, khung thời gian, thời điểm và nguồn, chưa có thị trường. Hai mã SCC hiện vẫn còn đủ dữ liệu vì chúng đến từ hai nguồn khác nhau. Nhưng đó là may mắn, không phải thiết kế: nếu một ngày cùng một nguồn cung cấp cả hai, một trong hai sẽ bị loại mà không báo lỗi. Cách sửa là thêm thị trường vào khoá và viết test va chạm ticker. Em chưa sửa, nên em ghi là giới hạn. Trên lát dữ liệu năm thị trường, nếu bỏ sàn khỏi khoá thì có một nghìn không trăm hai mươi ba cặp mã và ngày va chạm.

Em chưa thử các truy vấn ở quy mô một tỷ dòng. Em sẽ đo execution plan, số dòng phải đọc và độ trễ theo từng loại truy vấn trước khi quyết định thêm index hoặc thay đổi cách lưu.

Từ những gì đã làm, em thấy việc thêm index không phải lúc nào cũng giải quyết được vấn đề. Em ưu tiên kiểm tra điều kiện lọc và cách tổ chức dữ liệu trước.

---

## Slide 8 — Bottleneck và kế hoạch đo (13:30 – 15:15)

Quay lại câu hỏi một tỷ bản ghi, em giả định đây là bảng fact, mỗi dòng khoảng 100 đến 300 byte, chủ yếu thêm mới và đọc theo entity, thời gian. Khi đó dữ liệu thô vào khoảng 100 đến 300 GB chưa nén.

Những điểm em dự kiến cần kiểm tra gồm chi phí ghi và index khi insert, lượng dữ liệu phải đọc khi query, chi phí cập nhật hoặc ghi lại file, và chi phí xoá dữ liệu. Đây là các vấn đề dự kiến, chưa phải kết quả em đã đo tại quy mô một tỷ.

Các số liệu em có nằm ở cột đã làm: thời gian xử lý Spark, cấu trúc index của SQL Server và cách lưu Parquet. Cột còn lại là những phép đo cần thực hiện nếu mở rộng.

Em chưa có đủ bằng chứng để chọn một engine hoặc quyết định có cần sharding hay không. Em sẽ thử cách tổ chức dữ liệu hiện có trước, rồi dùng kết quả đo để quyết định.

Em cũng chưa kiểm thử backup, restore hay thay đổi schema ở quy mô một tỷ bản ghi. Đây là những điều phải làm rõ trước khi triển khai thật.

---

## Slide 9 — Crawl thực tế (15:15 – 17:10)

Sang phần crawling, trong các dự án em đã làm, khó khăn chủ yếu là nguồn trả dữ liệu không đầy đủ hoặc lỗi theo nhiều kiểu khác nhau. Em lấy hai ví dụ cụ thể.

Ví dụ đầu tiên: em crawl giá cho ba mươi mã Philippines, chín mươi lần thử, và không có một dòng nào dùng được. Trong đó bốn mươi chín lần trả về rỗng, ba mươi lần không ánh xạ được mã, mười một lần lỗi 404. Nếu chỉ ghi "thất bại" thì không biết sửa gì. Còn nếu coi rỗng là thành công thì dữ liệu thiếu sẽ âm thầm đi vào nghiên cứu.

Vì vậy em định nghĩa chín mã trạng thái. Rỗng, bị giới hạn tốc độ, bị chặn, không ánh xạ được, nhà cung cấp không sẵn sàng là những tình huống khác nhau và cần hành động khác nhau. Trước khi đổ lỗi cho nhà cung cấp, hệ thống chạy một phép thử mạng.

Ví dụ thứ hai là tin tức. Tám adapter, chỉ ba có dữ liệu, hai nguồn trả 403. Ba lần chạy trực tiếp cho ba nghìn không trăm bốn mươi chín, ba nghìn không trăm bốn mươi chín, rồi hai nghìn tám trăm mười dòng. Chênh lệch là do một lỗi tạm thời ở nguồn Indonesia, mất hai trăm ba mươi chín dòng, và pipeline đã gắn cờ. Ngược lại, khi replay từ dữ liệu thô đã lưu, không gọi mạng, em ra đúng hai nghìn tám trăm mười dòng và cùng một hash. Thu thập thì phụ thuộc nguồn, còn phép biến đổi thì phải tái lập được.

Trong pipeline em phân biệt trạng thái để biết cần xử lý gì. Nếu mã không map được thì kiểm tra lại bảng ánh xạ. Nếu bị rate limit thì chờ và thử lại theo chính sách nguồn. Nếu bị từ chối truy cập thì dừng. Em cũng giữ raw snapshot để có thể kiểm tra lại kết quả mà không cần gọi mạng.

---

## Slide 10 — VNFinLake trên AWS (17:10 – 19:10)

Đây là VNFinLake, đồ án cloud em đã triển khai trên AWS. Dữ liệu VN30 được lấy từ websocket và REST của DNSE, gom thành các batch nhỏ rồi ghi lên S3. DynamoDB lưu trạng thái xử lý, còn API và dashboard phục vụ việc xem dữ liệu.

Về kết quả đo: trong một phiên chiều ngày hai tháng Mười Hai, độ trễ P95 từ sự kiện của nhà cung cấp đến khi nằm bền trên S3 là năm phẩy bảy lăm giây, trên hơn ba mươi sáu nghìn sự kiện, đạt mục tiêu mười lăm giây. Một lần đo trước đó cho bốn mươi hai giây. Khi tách theo loại sự kiện, em thấy phần đuôi đến từ các nến đã đóng, vì nhà cung cấp phát chúng muộn. Đó là bài học: phải phân rã số đo trước khi kết luận hệ thống chậm.

Kho dữ liệu có hơn bốn mươi tám nghìn quan sát ngày và khoảng bảy trăm nghìn nến trong phiên. Luồng cuối ngày theo lịch chạy ngày bốn tháng Mười Hai thành công sau khoảng ba mươi lăm phút.

Đây là kết quả trong thời gian chạy đồ án, chưa đủ để kết luận độ tin cậy dài hạn. Em đã gỡ tài nguyên AWS ngày 7 tháng 12.

Vì sao em dùng micro-batch? Ghi từng sự kiện thành một object thì số lệnh ghi quá lớn và đọc lại rất chậm. Gom quá lâu thì độ trễ tăng và mất nhiều hơn nếu collector chết. Micro-batch là điểm cân bằng giữa hai phía. Tên batch sinh từ nội dung, nên khi gửi lại, S3 từ chối bản ghi đè và hệ thống coi như đã có. Bài học thứ hai là chi phí và phạm vi: máy thu thập REST chỉ cần chạy trong giờ làm việc, nên em đặt lịch bật tắt và một watchdog dừng máy chạy quá giới hạn.

---

## Slide 11 — Rate limit và phục hồi (19:10 – 21:05)

Ban đầu em giới hạn tốc độ gọi API trong từng tiến trình. Khi có thêm tiến trình thứ hai thì cách này không còn đảm bảo quota chung. Em chuyển trạng thái giới hạn tốc độ sang DynamoDB bằng conditional write, cách các lượt gọi cùng nguồn ít nhất 10,1 giây.

Và khi bị từ chối vì quá tốc độ, câu trả lời là chậm lại. Em không xoay IP, không dùng key thứ hai để né quota.

Về phục hồi, em thử ngắt kết nối giả lập ở phía client. Hệ thống phục hồi toàn trình sau khoảng một trăm mười một giây, không có bản trùng. Nhưng em chưa đo được bao nhiêu sự kiện bị mất trong khoảng đó, nên em không nói là không mất dữ liệu. Em cũng khôi phục hơn hai nghìn năm trăm object vào một không gian cô lập trong khoảng bảy mươi tám giây.

Các phần em chưa kiểm chứng gồm số sự kiện bị mất khi ngắt kết nối, dữ liệu chưa xác nhận trong journal khi container dừng, người nhận cảnh báo và khả năng khôi phục khác region. Em chưa gọi đây là disaster recovery hoàn chỉnh.

Điều em đã kiểm tra được là hệ thống chạy lại và không tạo bản trùng trong bài test. Chưa có bằng chứng về số dữ liệu mất nên em tách hai kết quả này rõ ràng.

---

## Slide 12 — Data governance (21:05 – 22:45)

Sau khi thu thập được dữ liệu, em phải kiểm tra xem các trường có cùng ý nghĩa giữa các nguồn hay không và dữ liệu có được phép sử dụng hay không.

Về chất lượng, mỗi nhà cung cấp có một bảng khả năng: có thời gian chính xác không, lọc theo ngày được không, có cần đăng nhập không. Bản ghi chỉ có ngày thì em không tự gán giờ. Một ví dụ cụ thể: trường volume của sàn Philippines thực ra là giá trị giao dịch, không phải số cổ phiếu. Em để NULL cho gần bốn mươi nghìn dòng, vì một con số sai nguy hiểm hơn một ô trống.

Với tin tức, em xoá mười lăm bản trùng theo ID và URL, còn hơn một nghìn tiêu đề lặp thì chỉ gắn cờ, không xoá bằng chứng. Các bài đăng lại từ cùng một hãng thông tấn không được tính là nguồn độc lập. Bản ghi chỉ có ticker và sàn mà chưa chứng minh được định danh thì giữ trạng thái chưa giải quyết.

Về quyền truy cập, gặp 403 thì dừng, không vượt đăng nhập, CAPTCHA hay paywall. Pipeline tin chỉ giữ metadata và hash. Tình trạng giấy phép được ghi theo nguồn, và có nguồn em ghi thẳng là chưa xác minh. File robots em mới kiểm tra thủ công; chuẩn RFC 9309 cũng nói rõ robots không phải là sự cho phép.

Khi nhà cung cấp thay đổi cấu trúc, em có thể phát hiện lỗi qua các bước kiểm tra và đối chiếu dữ liệu gốc. Em chưa triển khai contract test hoặc schema registry đầy đủ.

---

## Slide 13 — Đóng góp nghiên cứu (22:45 – 24:15)

Những pipeline trên chủ yếu phục vụ nghiên cứu định lượng của em. Hai vấn đề em rất quan tâm là dữ liệu phải đúng thời điểm và các kết quả phải kiểm tra lại được.

Bài toán đầu là survivorship và look-ahead bias. Nếu dùng danh sách thành viên chỉ số hiện nay cho dữ liệu quá khứ, kết quả sẽ đẹp giả. Em dựng lại thành viên theo thời điểm, và không coi ticker là định danh.

Bài toán thứ hai là tái lập. Cổng H5 khoá đầu vào và yêu cầu hai cổng kiểm tra cùng đạt; ba mươi ba test đạt, hơn một triệu dòng panel khớp.

Bài toán thứ ba là leakage theo thời gian. Temporal guard đã quét hơn hai mươi mốt triệu dòng và không phát hiện vi phạm. Các bảng số được tính lại từ dự báo đã giao, sai lệch ở mức làm tròn máy. Phạm vi của phần này là kiểm tra lại byte và số, chưa phải chạy lại toàn bộ huấn luyện.

Cuối cùng, ledger trên đĩa cho phép đối chiếu gần hai mươi triệu dòng mà không cần giữ hết trong RAM.

Qua các dự án này, em tích luỹ kinh nghiệm về thiết kế dữ liệu, theo dõi nguồn gốc và kiểm chứng kết quả. Khi có sai lệch, em muốn truy được từ con số trong báo cáo về dữ liệu và lần chạy tạo ra nó.

---

## Slide 14 — Kết luận (24:15 – 25:00)

Tóm lại, em đã có kinh nghiệm thiết kế database, xây dựng pipeline dữ liệu nhiều nguồn, triển khai trên AWS và kiểm tra dữ liệu nghiên cứu ở mức hàng chục triệu dòng.

Với các nội dung chưa làm như việc quản lý một tỷ dòng và khôi phục khác region, em chưa có kết quả thực nghiệm để kết luận. Em sẵn sàng trao đổi về cách tiếp cận và những gì cần kiểm thử.

Trong quá trình thực hiện, em sử dụng OpenAI Codex và Hermes Agent (DeepSeek) hỗ trợ code, tài liệu và slide; Claude Code và ChatGPT hỗ trợ rà soát, viết lại và trình bày. Em chịu trách nhiệm về nội dung và kết quả đã kiểm tra. Em cảm ơn anh chị.