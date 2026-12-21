# TEMIX Part 2 — Kịch bản thuyết trình (tiếng Việt)

Bộ slide: `TEMIX_Part2_Slides.pdf` / `.pptx` — 14 slide, 16:9.
Đây là lời nói đầy đủ, đọc được nguyên văn. Mục tiêu khoảng 25 phút ở nhịp 200–220 âm tiết mỗi phút
(ước tính, cần tập đọc và bấm giờ). Hỏi đáp: khoảng 20 phút.

Nhãn trên slide: **IMPL** = đã có code; **TEST** = đã kiểm thử, có kết quả; **RUN** = đã chạy trên dữ liệu hoặc hạ tầng
thật; **LIMIT** = giới hạn hiện tại; **NEXT** = chưa làm.

---

## Slide 1 — Mở đầu (0:00 – 1:25)

Em chào anh chị. Em là Lương Minh Quân. Trong khoảng hai mươi lăm phút tới, em sẽ trả lời hai câu hỏi của đề bài. Câu thứ nhất: một bảng có một tỷ bản ghi thì insert, update, delete và query thế nào cho hiệu quả, và sẽ gặp vấn đề gì. Câu thứ hai: thu thập dữ liệu web khó ở đâu và giải quyết thế nào.

Em không trả lời thuần lý thuyết. Em trả lời bằng những hệ thống em đã xây dựng: một lakehouse dữ liệu thị trường, một data lake trên AWS, một cơ sở dữ liệu SQL Server, các pipeline thu thập giá và tin tức, và bộ công cụ kiểm tra khả năng tái lập cho nghiên cứu.

Em cũng xin nói rõ phạm vi ngay từ đầu. Mức lớn nhất em đã làm là hàng chục triệu dòng, chưa phải một tỷ. Phần một tỷ dòng là thiết kế của em, dựa trên những gì em đã làm và đã gặp. Trên slide có các nhãn: đã có code, đã kiểm thử, đã chạy thật, giới hạn, và việc chưa làm. Anh chị có thể dựa vào nhãn để hỏi em.

Câu trả lời ngắn là thế này. Với bảng một tỷ dòng, em phân vùng theo thời gian, nạp theo cách chạy lại được, sửa bằng cách thêm bản mới, xoá bằng cách bỏ cả partition, và đo trước khi chọn công cụ. Với crawling, em phân loại mọi lỗi, điều phối tốc độ tập trung, giữ dữ liệu thô, và dừng khi bị từ chối.

---

## Slide 2 — Các hệ thống đã xây dựng (1:25 – 3:10)

Đây là bản đồ những gì em đã làm. Em đi nhanh qua sáu dòng.

Thứ nhất là VSEF lakehouse, phục vụ nghiên cứu. Đó là pipeline dữ liệu giá của năm thị trường trong khu vực, chạy trên Spark và Parquet. Bảng hiện tại có khoảng mười một phẩy tám triệu dòng với hai trăm năm mươi ba mã.

Thứ hai là VNFinLake, đồ án môn Điện toán đám mây. Đây là data lake trên AWS, dùng S3, DynamoDB, Step Functions và một collector thu thập trực tiếp. Hệ thống đã chạy thật trên AWS; ngày bảy tháng Mười Hai em đã gỡ tài nguyên.

Thứ ba là MarketLab VN30, đồ án môn Hệ quản trị cơ sở dữ liệu, trên SQL Server 2025, với mười ba bảng, trigger và stored procedure.

Thứ tư là pipeline tin tức với tám provider adapter. Thứ năm là một ledger dùng để đối chiếu gần hai mươi triệu dòng kết quả mô hình. Cuối cùng là các cổng kiểm tra tái lập, gọi là H5 và ICUE.

Điều quan trọng ở slide này là dòng cuối. Bảng lớn nhất em nạp là mười một phẩy tám triệu dòng, file lớn nhất em xử lý là mười chín phẩy chín triệu dòng. Em chưa chạy một tỷ dòng và không có cam kết mức dịch vụ production nào. Những gì em mang đến là các quyết định kỹ thuật đã được thử trên dữ liệu thật, và hiểu biết cụ thể về chỗ chúng sẽ gãy khi lớn hơn.

Em chọn sáu dòng này vì mỗi dòng có một loại bằng chứng khác nhau. Có chỗ là log chạy thật, có chỗ là kết quả kiểm thử, có chỗ là hash của dữ liệu. Khi em nói một con số, em chỉ được vào file hoặc log sinh ra nó. Trong phần sau em sẽ đi theo hai câu hỏi của đề, và kéo ví dụ từ đúng những hệ thống này, thay vì mô tả từng dự án một.

---

## Slide 3 — Thiết kế CSDL (3:10 – 5:15)

Em bắt đầu câu hỏi một bằng thiết kế dữ liệu, vì với bảng lớn, nếu khoá sai thì tối ưu về sau không cứu được.

Trong MarketLab, bảng giá ngày có khoá chính gồm ba cột: dataset, mã cổ phiếu và ngày giao dịch. Em đưa dataset vào khoá để hai nguồn dữ liệu, hoặc hai phiên bản, không bao giờ ghi đè lẫn nhau. Bảng này có khoá ngoại tới bảng lịch phiên, nên không thể có giá vào một ngày không giao dịch. Nó cũng có ràng buộc kiểm tra: giá phải dương, giá cao phải lớn hơn hoặc bằng giá mở, giá đóng và giá thấp.

Index phụ đảo thứ tự cột, đặt ngày lên trước mã, và kèm thêm giá đóng cùng khối lượng. Nhờ vậy truy vấn lấy toàn thị trường trong một phiên đọc thẳng từ index, không phải quay lại bảng gốc.

Bảng thành viên chỉ số lưu theo khoảng hiệu lực, có trigger chặn hai khoảng chồng nhau. Bảng cổ phiếu chỉ duy nhất theo cặp thị trường và ticker, vì ticker không duy nhất toàn cầu.

Một quyết định em muốn nhấn mạnh là ở bảng dự báo. Ban đầu ngày mục tiêu nằm lặp lại trên từng dòng dự báo. Em tách nó sang một bảng riêng theo lần chạy và ngày gốc, để đạt dạng chuẩn ba. Script migration chạy trong transaction, và nếu phát hiện một ngày gốc có hai ngày mục tiêu khác nhau thì nó từ chối chạy, không tự đoán.

Tổng cộng có mười ba bảng, mười guard trigger, bốn index phụ và bốn stored procedure. Bốn mươi bốn ca kiểm thử SQL và mười sáu truy vấn nghiệp vụ đều đạt.

Vì sao em đặt ràng buộc ở database chứ không chỉ kiểm tra trong ứng dụng? Vì một bảng thường có nhiều đường ghi: script nạp, procedure, người sửa tay. Ràng buộc ở database áp dụng cho tất cả. Cái giá phải trả là mỗi lần ghi tốn thêm kiểm tra, và trigger khó gỡ lỗi hơn code ứng dụng. Ở quy mô một tỷ dòng, em sẽ cân nhắc chuyển một số kiểm tra sang bước staging, trước khi nạp bulk, rồi giữ lại trong database những ràng buộc bảo vệ định danh và khoá.

---

## Slide 4 — Pipeline lakehouse (5:15 – 7:15)

Slide này là pipeline nạp dữ liệu của lakehouse, đi từ trái sang phải.

Nguồn gồm file cục bộ và các nhà cung cấp như Yahoo, vnstock và sàn Philippines. Lần chạy gần nhất quét một nghìn bốn trăm hai mươi chín file. Bước kiểm tra dùng Spark để loại các dòng giá không hợp lệ và khử trùng theo khoá logic. Sau đó dữ liệu được ghi ra Parquet, phân vùng theo thị trường, khung thời gian và mã. Cuối cùng bảng mới được đổi vào chỗ bảng cũ, và mỗi file đầu vào có một dòng manifest ghi số dòng đọc, số dòng nhận, số dòng bị loại và lỗi nếu có.

Kết quả của lần chạy đó: năm trăm năm mươi sáu file thành công, tám trăm bảy mươi ba file được bỏ qua, không file nào lỗi. Đọc mười tám phẩy một triệu dòng, chuẩn hoá mười hai phẩy một triệu dòng trong một trăm hai mươi mốt giây trên một máy. Bảng hiện tại chiếm một trăm bảy mươi bảy mebibyte, tức khoảng mười lăm phẩy bảy byte mỗi dòng.

Mỗi dòng đều giữ nguồn, mã lần chạy và thời điểm tạo, cập nhật, nên em truy được một con số đến từ đâu.

Và đây là điểm yếu em biết rõ. Bước publish đang xoá thư mục cũ rồi đổi tên thư mục mới. Hai thao tác này không nguyên tử: nếu máy crash ở giữa thì bảng tạm thời không tồn tại. Ở hệ thống AWS em dùng cách khác, chuyển pointer trong transaction, em sẽ nói ở slide sáu.

Có hai quyết định em muốn giải thích. Thứ nhất, em phân vùng theo thị trường, khung thời gian và mã vì đó là cách dữ liệu được đọc: gần như mọi truy vấn đều chỉ định một thị trường và một mã. Mặt trái là số file tăng theo số mã, mỗi file khá nhỏ, trung bình khoảng hai mươi chín nghìn dòng. Ở một tỷ dòng với rất nhiều mã, em sẽ không phân vùng theo từng mã nữa, mà phân vùng theo thời gian và gom mã thành nhóm. Thứ hai, em kiểm tra và loại dòng lỗi trước khi ghi, để bảng chính không bao giờ chứa dữ liệu đã biết là sai.

---

## Slide 5 — Insert (7:15 – 9:20)

Về insert, nguyên tắc đầu tiên của em là: chạy lại phải an toàn. Ở quy mô lớn, job chắc chắn sẽ có lúc bị ngắt giữa chừng, và câu hỏi là chạy lại thì có tạo bản trùng không.

Ở SQL Server, procedure chèn giá giữ khoá trên dòng cần kiểm tra cho đến khi kết thúc transaction. Nếu khoá đã tồn tại với đúng giá trị đó thì bỏ qua. Nếu khoá tồn tại nhưng giá trị khác thì báo lỗi, trừ khi người gọi cho phép cập nhật một cách rõ ràng. Lần backfill thật đã chèn hai mươi bảy nghìn ba trăm mười bảy dòng, giữ nguyên bảy trăm tám mươi dòng, không có xung đột nào.

Ở S3, tên của mỗi batch được sinh từ hash nội dung, và lệnh ghi có điều kiện chỉ thành công khi object chưa tồn tại. Sau khi ghi, hệ thống kiểm tra lại mã SHA-256 phía server. Retry vì vậy không thể ghi đè.

Với ledger đối chiếu, em gặp bài toán là giữ gần hai mươi triệu khoá trong một dictionary Python thì tốn RAM. Em chuyển sang SQLite trên đĩa, khoá ghép, ghi theo lô sáu mươi lăm nghìn năm trăm ba mươi sáu dòng.

Để lên một tỷ dòng, em sẽ làm bốn việc hiện chưa làm: nạp bulk từng partition với dữ liệu đã sắp theo khoá; tạo index phụ sau khi nạp; bỏ vòng lặp cursor theo từng mã trong procedure áp phiên, vì ba mươi mã thì được nhưng một trăm nghìn mã thì không; và đo tốc độ nạp thật, vì các con số một trăm hai mươi mốt giây và hai trăm lẻ tám giây không phải benchmark cho một tỷ dòng.

Một đánh đổi cần nói là index. Giữ đủ index trong lúc nạp thì đọc được ngay, nhưng mỗi dòng ghi phải cập nhật nhiều cấu trúc. Tắt index rồi dựng lại thì nạp nhanh hơn, nhưng trong thời gian đó truy vấn chậm. Với bảng chủ yếu thêm mới theo ngày, em sẽ nạp vào một partition mới chưa ai đọc, dựng index trên đó, rồi mới gắn vào bảng chính. Như vậy người đọc không bị ảnh hưởng. Đây là thiết kế em đề ra, chưa phải việc em đã chạy.

---

## Slide 6 — Update và delete (9:20 – 11:35)

Về update, ở bảng rất lớn, sửa ngẫu nhiên từng dòng là thao tác đắt: tách trang, phình bảng, index phải cập nhật, và row store còn tích nợ vacuum. Cách em dùng là không sửa đè.

Với dữ liệu thành viên chỉ số, mỗi thay đổi tạo một khoảng hiệu lực mới. Từ hai nghìn không trăm chín mươi sáu sự kiện trích xuất, bảng khoảng hiệu lực tăng từ hai nghìn không trăm mười dòng ở phiên bản năm lên hai nghìn sáu trăm bảy mươi dòng ở phiên bản bảy. Phiên bản cũ vẫn truy vấn được, nên tái lập được kết quả đã chạy trước đó.

Với việc công bố dữ liệu mới trên AWS, em không chép đè mà ghi ra phiên bản mới rồi chuyển một pointer. Khó ở chỗ: một tiến trình đã mất quyền vẫn có thể tưởng mình còn quyền. Nên em gộp trong một transaction DynamoDB: kiểm tra đúng chủ lease, đúng số fence, lease còn hạn, và generation của pointer đúng như mong đợi. Thiếu một điều kiện thì không có gì thay đổi.

Em kiểm thử tranh chấp mười vòng, mỗi vòng mười hai tiến trình, mỗi vòng đúng một tiến trình giành được lease, và không lần ghi nào của chủ cũ được chấp nhận. Em nói rõ: test chạy trên bảng tạm cô lập, không gọi hàm Lambda đã triển khai.

Còn delete thì em chưa triển khai, nên em chỉ trình bày phương án. Nếu retention trùng với khoá phân vùng theo thời gian, bỏ cả partition là rẻ nhất, rủi ro là chọn sai biên. Bulk delete sinh nhiều log và dead tuple. Soft delete thì ghi rẻ nhưng mọi truy vấn phải nhớ lọc. Riêng yêu cầu xoá toàn bộ dữ liệu của một entity là bài toán khác: phải có index theo entity trên cả bản thô, bản đã xử lý và backup.

Cách giữ lịch sử cũng có giá. Người đọc phải biết mình muốn trạng thái tại thời điểm nào, và truy vấn phải lọc theo khoảng hiệu lực. Nếu ai đó quên điều kiện này, họ sẽ đếm một mã nhiều lần. Vì vậy em coi quy ước khoảng, tính từ đầu khoảng và không tính cuối khoảng, là một phần của hợp đồng dữ liệu. Còn nếu bài toán đổi sang sửa từng dòng rất thường xuyên, ví dụ số dư tài khoản, em sẽ không dùng cách này mà dùng row store và cập nhật tại chỗ, kèm ngân sách cho vacuum.

---

## Slide 7 — Query (11:35 – 13:30)

Về query, em thiết kế khoá và index theo cách dữ liệu được đọc. Có ba kiểu đọc khác nhau: tra một điểm, quét một dải thời gian, và tổng hợp lớn. Không cấu trúc nào tối ưu cả ba.

Với truy vấn theo phiên, em dùng covering index. Với dữ liệu lịch sử, partition path theo thị trường, khung thời gian và mã cho phép Spark bỏ qua phần không liên quan. Em kiểm tra trên toàn bộ mười một phẩy tám triệu dòng và không có nhóm nào trùng theo khoá logic.

Bên phải là một vấn đề em phát hiện khi rà soát lại code. Ticker SCC là Semirara ở Philippines, và cũng là Siam Cement ở Thái Lan. Khoá khử trùng của lakehouse hiện gồm mã, khung thời gian, thời điểm và nguồn, chưa có thị trường. Hai mã SCC hiện vẫn còn đủ dữ liệu vì chúng đến từ hai nguồn khác nhau. Nhưng đó là may mắn, không phải thiết kế: nếu một ngày cùng một nguồn cung cấp cả hai, một trong hai sẽ bị loại mà không báo lỗi. Cách sửa là thêm thị trường vào khoá và viết test va chạm ticker. Em chưa sửa, nên em ghi là giới hạn. Trên lát dữ liệu năm thị trường, nếu bỏ sàn khỏi khoá thì có một nghìn không trăm hai mươi ba cặp mã và ngày va chạm.

Ở một tỷ dòng, em sẽ thêm phân trang theo khoá thay cho offset lớn, BRIN index theo thời gian nếu dữ liệu được nạp đúng thứ tự, và một bản sao dạng cột cho các truy vấn quét.

Khi một truy vấn chậm, em kiểm tra theo thứ tự: bộ lọc có nằm trong khoá phân vùng hay không; execution plan có dùng index hay quét toàn bảng; index có đủ cột để khỏi quay lại bảng gốc; và thống kê có cũ hay không. Thêm index không phải lúc nào cũng là câu trả lời, vì mỗi index làm insert và update chậm hơn. Em cũng tránh phân trang bằng offset lớn, vì database vẫn phải đọc rồi bỏ toàn bộ các dòng phía trước.

---

## Slide 8 — Bottleneck và kế hoạch đo (13:30 – 15:15)

Đây là phần trả lời trực tiếp câu "sẽ gặp vấn đề gì ở quy mô này". Giả định tải của em: một bảng fact một tỷ dòng, mỗi dòng một trăm đến ba trăm byte, tức một trăm đến ba trăm gigabyte chưa nén, chủ yếu thêm mới, đọc theo entity và thời gian, hiếm khi sửa và xoá.

Khi insert hàng loạt, nghẽn đầu tiên là chi phí ghi index và write-ahead log. Khi đọc điểm, là partition nóng và I/O ngẫu nhiên. Khi quét dải, là thời gian lập kế hoạch khi có quá nhiều partition, và bộ nhớ. Khi sửa, là bảng phình và chi phí ghi lại file. Khi xoá, là vacuum và các bản sao.

Cột "đã có" là những gì em đã đo hoặc làm. Cột cuối là những gì em sẽ đo trước khi quyết định: số dòng mỗi giây khi nạp một partition, độ trễ P95 của tra điểm, thời gian quét theo độ rộng dải, chi phí ghi lại một partition, và thời gian xoá một entity.

Nếu số đo cho thấy một máy không đủ, thứ tự mở rộng của em là phân vùng trước, thêm bản đọc dạng cột, rồi mới đến sharding. Sharding tăng thông lượng quét, nhưng tra cứu và cập nhật trải trên nhiều entity sẽ tốn hơn, và vận hành khó hơn nhiều. Em không muốn trả chi phí đó khi chưa có số đo bắt buộc.

Em cũng muốn nói về những vấn đề không nằm ở truy vấn. Ở quy mô này, backup và restore mất rất lâu, nên phải tính theo từng partition. Thay đổi schema, ví dụ thêm một cột có giá trị mặc định hoặc tạo index mới, có thể khoá bảng, nên phải làm trực tuyến hoặc làm theo từng partition. Và giám sát phải theo dõi độ lệch giữa các partition, vì một partition nóng có thể làm hỏng độ trễ trong khi số trung bình vẫn đẹp.

---

## Slide 9 — Crawl thực tế (15:15 – 17:10)

Sang câu hỏi hai. Khó khăn lớn nhất em gặp không phải là viết parser, mà là biết chính xác mình đang thiếu gì và vì sao.

Ví dụ đầu tiên: em crawl giá cho ba mươi mã Philippines, chín mươi lần thử, và không có một dòng nào dùng được. Trong đó bốn mươi chín lần trả về rỗng, ba mươi lần không ánh xạ được mã, mười một lần lỗi 404. Nếu chỉ ghi "thất bại" thì không biết sửa gì. Còn nếu coi rỗng là thành công thì dữ liệu thiếu sẽ âm thầm đi vào nghiên cứu.

Vì vậy em định nghĩa chín mã trạng thái. Rỗng, bị giới hạn tốc độ, bị chặn, không ánh xạ được, nhà cung cấp không sẵn sàng là những tình huống khác nhau và cần hành động khác nhau. Trước khi đổ lỗi cho nhà cung cấp, hệ thống chạy một phép thử mạng.

Ví dụ thứ hai là tin tức. Tám adapter, chỉ ba có dữ liệu, hai nguồn trả 403. Ba lần chạy trực tiếp cho ba nghìn không trăm bốn mươi chín, ba nghìn không trăm bốn mươi chín, rồi hai nghìn tám trăm mười dòng. Chênh lệch là do một lỗi tạm thời ở nguồn Indonesia, mất hai trăm ba mươi chín dòng, và pipeline đã gắn cờ. Ngược lại, khi replay từ dữ liệu thô đã lưu, không gọi mạng, em ra đúng hai nghìn tám trăm mười dòng và cùng một hash. Thu thập thì phụ thuộc nguồn, còn phép biến đổi thì phải tái lập được.

Về phân loại lỗi, nguyên tắc của em là mỗi trạng thái phải dẫn tới một hành động. Bị giới hạn tốc độ thì chờ rồi thử lại. Không ánh xạ được mã thì sửa bảng ánh xạ, thử lại cũng vô ích. Bị chặn thì dừng và tìm nguồn có phép. Lỗi mạng ở phía mình thì không được ghi là nhà cung cấp không có dữ liệu. Khi số lượng nguồn tăng lên, em sẽ thêm hàng đợi riêng cho từng host, giới hạn số kết nối đồng thời, và circuit breaker để một nguồn đang lỗi không chiếm hết worker.

---

## Slide 10 — VNFinLake trên AWS (17:10 – 19:10)

Đây là hệ thống thu thập trực tiếp em đã triển khai trên AWS. Luồng đi từ nhà cung cấp dữ liệu qua websocket và REST, cho ba mươi mã VN30. Collector gom sự kiện thành các batch nhỏ và giữ một journal cho những batch chưa được xác nhận. Dữ liệu thô được ghi vào S3 theo ngày và giờ, không sửa, có kiểm tra SHA-256. DynamoDB giữ lease và pointer, rồi API và dashboard đọc dữ liệu đã công bố.

Về kết quả đo: trong một phiên chiều ngày hai tháng Mười Hai, độ trễ P95 từ sự kiện của nhà cung cấp đến khi nằm bền trên S3 là năm phẩy bảy lăm giây, trên hơn ba mươi sáu nghìn sự kiện, đạt mục tiêu mười lăm giây. Một lần đo trước đó cho bốn mươi hai giây. Khi tách theo loại sự kiện, em thấy phần đuôi đến từ các nến đã đóng, vì nhà cung cấp phát chúng muộn. Đó là bài học: phải phân rã số đo trước khi kết luận hệ thống chậm.

Kho dữ liệu có hơn bốn mươi tám nghìn quan sát ngày và khoảng bảy trăm nghìn nến trong phiên. Luồng cuối ngày theo lịch chạy ngày bốn tháng Mười Hai thành công sau khoảng ba mươi lăm phút.

Em nói rõ giới hạn: số lần quan sát còn ít, chưa đủ để nói về độ tin cậy dài hạn, không có SLA, và tài nguyên đã được gỡ ngày bảy tháng Mười Hai. Em gọi đây là hệ thống đã triển khai và đo được, không phải dịch vụ production đang chạy.

Vì sao em dùng micro-batch? Ghi từng sự kiện thành một object thì số lệnh ghi quá lớn và đọc lại rất chậm. Gom quá lâu thì độ trễ tăng và mất nhiều hơn nếu collector chết. Micro-batch là điểm cân bằng giữa hai phía. Tên batch sinh từ nội dung, nên khi gửi lại, S3 từ chối bản ghi đè và hệ thống coi như đã có. Bài học thứ hai là chi phí và phạm vi: máy thu thập REST chỉ cần chạy trong giờ làm việc, nên em đặt lịch bật tắt và một watchdog dừng máy chạy quá giới hạn.

---

## Slide 11 — Rate limit và phục hồi (19:10 – 21:05)

Về giới hạn tốc độ, ban đầu em dùng cách quen thuộc: giãn request có jitter và backoff luỹ thừa. Sau đó em nhận ra một lỗ hổng: limiter nằm trong một tiến trình, nên khi có tiến trình thứ hai, hoặc khi container khởi động lại, giới hạn bị vượt. Em chuyển việc giữ chỗ lượt gọi vào DynamoDB bằng một lệnh ghi có điều kiện, mỗi nguồn cách nhau ít nhất mười phẩy một giây. Trạng thái nằm ngoài tiến trình nên khởi động lại không xoá được.

Và khi bị từ chối vì quá tốc độ, câu trả lời là chậm lại. Em không xoay IP, không dùng key thứ hai để né quota.

Về phục hồi, em thử ngắt kết nối giả lập ở phía client. Hệ thống phục hồi toàn trình sau khoảng một trăm mười một giây, không có bản trùng. Nhưng em chưa đo được bao nhiêu sự kiện bị mất trong khoảng đó, nên em không nói là không mất dữ liệu. Em cũng khôi phục hơn hai nghìn năm trăm object vào một không gian cô lập trong khoảng bảy mươi tám giây.

Các giới hạn còn lại: journal đang nằm trên bộ nhớ tạm của container, nên mất container là mất phần chưa xác nhận. Có mười tám cảnh báo được nối nhưng chưa có người nhận nào xác nhận đăng ký. Và khôi phục mới thử trong cùng một region, chưa phải disaster recovery. Đó là ba việc em sẽ làm tiếp.

Điểm chung của hai câu chuyện này là trạng thái quan trọng không được nằm trong bộ nhớ của một tiến trình. Rate limit, lease và pointer đều phải ở một nơi mà tiến trình mới đọc được. Và khi báo cáo phục hồi, em tách ba câu hỏi: hệ thống có chạy lại không, có tạo bản trùng không, và có mất dữ liệu không. Trả lời được hai câu đầu không có nghĩa là đã trả lời câu thứ ba. Muốn trả lời câu thứ ba cần số thứ tự từ nhà cung cấp hoặc một lần đối soát với nguồn.

---

## Slide 12 — Data governance (21:05 – 22:45)

Crawl được mới là một nửa. Nửa còn lại là dữ liệu có dùng được và có được phép dùng không.

Về chất lượng, mỗi nhà cung cấp có một bảng khả năng: có thời gian chính xác không, lọc theo ngày được không, có cần đăng nhập không. Bản ghi chỉ có ngày thì em không tự gán giờ. Một ví dụ cụ thể: trường volume của sàn Philippines thực ra là giá trị giao dịch, không phải số cổ phiếu. Em để NULL cho gần bốn mươi nghìn dòng, vì một con số sai nguy hiểm hơn một ô trống.

Với tin tức, em xoá mười lăm bản trùng theo ID và URL, còn hơn một nghìn tiêu đề lặp thì chỉ gắn cờ, không xoá bằng chứng. Các bài đăng lại từ cùng một hãng thông tấn không được tính là nguồn độc lập. Bản ghi chỉ có ticker và sàn mà chưa chứng minh được định danh thì giữ trạng thái chưa giải quyết.

Về quyền truy cập, gặp 403 thì dừng, không vượt đăng nhập, CAPTCHA hay paywall. Pipeline tin chỉ giữ metadata và hash. Tình trạng giấy phép được ghi theo nguồn, và có nguồn em ghi thẳng là chưa xác minh. File robots em mới kiểm tra thủ công; chuẩn RFC 9309 cũng nói rõ robots không phải là sự cho phép.

Một vấn đề nữa là nguồn thay đổi mà không báo trước. Trang đổi cấu trúc, parser vẫn chạy nhưng trả về cột rỗng. Cách em giảm rủi ro là giữ nguyên payload thô và phiên bản pipeline trên từng dòng, để khi sửa parser có thể dựng lại từ dữ liệu cũ. Bước tiếp theo em muốn làm là contract test cho từng adapter trên mẫu đã lưu, để lỗi xuất hiện ngay khi build chứ không phải sau khi dữ liệu sai đã vào bảng.

---

## Slide 13 — Đóng góp nghiên cứu (22:45 – 24:15)

Những kỹ thuật vừa rồi phục vụ một mục tiêu nghiên cứu: kết quả phải dùng đúng thông tin có tại thời điểm đó, và người khác kiểm tra lại được.

Bài toán đầu là survivorship và look-ahead bias. Nếu dùng danh sách thành viên chỉ số hiện nay cho dữ liệu quá khứ, kết quả sẽ đẹp giả. Em dựng lại thành viên theo thời điểm, và không coi ticker là định danh.

Bài toán thứ hai là tái lập. Cổng H5 khoá đầu vào và yêu cầu hai cổng kiểm tra cùng đạt; ba mươi ba test đạt, hơn một triệu dòng panel khớp.

Bài toán thứ ba là leakage theo thời gian. Temporal guard đã quét hơn hai mươi mốt triệu dòng và không phát hiện vi phạm. Các bảng số được tính lại từ dự báo đã giao, sai lệch ở mức làm tròn máy. Phạm vi của phần này là kiểm tra lại byte và số, chưa phải chạy lại toàn bộ huấn luyện.

Cuối cùng, ledger trên đĩa cho phép đối chiếu gần hai mươi triệu dòng mà không cần giữ hết trong RAM.

Vì sao điều này liên quan đến một vị trí Data Engineering? Vì câu hỏi người dùng dữ liệu hay hỏi nhất là: con số này từ đâu ra, và tôi có tin được không. Muốn trả lời, pipeline phải lưu được phiên bản đầu vào, cấu hình và số dòng ở từng bước. Một ví dụ: khi đối chiếu seed-level với dữ liệu đã gộp, em yêu cầu từng khoá khớp chính xác thay vì chỉ so tổng, vì hai lỗi ngược chiều có thể triệt tiêu nhau trong một con số tổng.

---

## Slide 14 — Kết luận (24:15 – 25:00)

Tóm lại, điều em mang được là: thiết kế schema, khoá và ràng buộc; viết pipeline chạy lại an toàn và có manifest; publish bằng lease, fencing và pointer; phân loại lỗi và nói rõ giới hạn.

Việc em sẽ làm tiếp là đo năm con số cho quy mô một tỷ dòng, thêm thị trường vào khoá khử trùng, làm bước publish của lakehouse nguyên tử, và đưa journal lên nơi bền kèm cảnh báo tới người trực.

Về công cụ, em có dùng OpenAI Codex và Hermes Agent để hỗ trợ viết code, tài liệu và slide, và Claude Code để rà soát, đối chiếu số liệu, soạn lời thuyết trình, dịch và dàn trang. Em định hướng, kiểm tra kết quả và chịu trách nhiệm. Em xin cảm ơn anh chị và sẵn sàng nhận câu hỏi.
