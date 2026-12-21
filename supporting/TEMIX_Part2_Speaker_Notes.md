# TEMIX Part 2 — Lời trình bày

## Slide 1 — Bảng một tỷ dòng và thu thập dữ liệu web

Em chào anh chị, em là Lương Minh Quân. Em xin trả lời hai câu hỏi bằng cùng một ví dụ là dữ liệu giá cổ phiếu. Đầu tiên, khi bảng đã có một tỷ dòng, làm sao để thêm giá mới và tra giá cũ mà người dùng không phải chờ quá lâu? Sau đó, em sẽ đi ngược về nguồn dữ liệu. Nếu trang web trả về ít dòng hơn hôm qua, làm sao biết là hôm nay thực sự ít dữ liệu hay chương trình đã bỏ sót?

---

## Slide 2 — Bảng một tỷ dòng sẽ được dùng thế nào?

Đây là phương án em đề xuất. Em chưa chạy thử với một tỷ dòng. Em chọn ví dụ giá theo ngày vì ở đây có hai nhu cầu khá khác nhau. Người dùng thường xem lịch sử của một cổ phiếu, còn mỗi ngày hệ thống lại phải ghi giá của nhiều mã cùng lúc. Một chi tiết dễ nhầm là mã SCC xuất hiện ở cả Philippines và Thái Lan. Vì vậy em xác định cổ phiếu theo thị trường và mã giao dịch rồi cấp mã nội bộ riêng. Em cũng giữ nguồn để hai nơi báo giá khác nhau không ghi đè lên nhau. Chia theo tháng chỉ có ích khi câu truy vấn có điều kiện ngày phù hợp. Nếu phải đọc toàn bộ lịch sử thì vẫn phải đi qua nhiều tháng.

---

## Slide 3 — Thêm dữ liệu theo lô

Giả sử em nhận được tệp giá cuối ngày. Nếu chương trình gửi từng dòng rồi chờ cơ sở dữ liệu trả lời, thời gian chờ sẽ lặp lại rất nhiều lần. Em dùng COPY để chuyển nhiều dòng một lượt vào bảng tạm. Ở đây em có thể phát hiện một mã không hợp lệ trước khi chạm vào bảng chính. Sau đó em dùng INSERT SELECT để đưa dữ liệu đã kiểm tra sang bảng chính. Ràng buộc duy nhất vẫn cần thiết vì hai tiến trình có thể cùng ghi một dòng. Nếu kết nối đứt ngay sau khi ghi xong và em gửi lại tệp, dòng cùng khóa và cùng giá được bỏ qua. Cùng khóa nhưng khác giá thì chuyển sang bước kiểm tra sửa giá. Em sẽ thử vài cỡ lô và theo dõi cả tốc độ nạp lẫn thời gian người dùng chờ.

---

## Slide 4 — Sửa đúng dòng khi nguồn đính chính giá

Ví dụ minh họa, nguồn báo giá đúng là 102 thay vì 100. Trong lúc em kiểm tra, một người khác có thể đã sửa dòng đó thành 101. Nếu chỉ lọc theo mã, ngày và nguồn, em có thể ghi đè thay đổi vừa rồi. Vì thế em thêm điều kiện giá hiện tại vẫn là 100. Nếu số dòng cập nhật bằng không, em đọc lại. Có thể giá đã được sửa thành 102, cũng có thể em đang dùng sai khóa hoặc đã có bản sửa khác. Khi cần sửa cả tháng, em xử lý từng nhóm theo cùng thứ tự khóa để giảm nguy cơ hai tiến trình chờ nhau. Cách chia lô này giả định từng nhóm được phép hoàn tất riêng. Nếu cả đợt sửa phải có hiệu lực cùng lúc thì em cần giữ yêu cầu đó.

---

## Slide 5 — Xóa vài dòng và xóa cả tháng khác nhau thế nào?

Nếu một nhà cung cấp gửi sai dữ liệu của vài mã, em chỉ xóa đúng những dòng thuộc nguồn đó. Xóa nguyên tháng sẽ làm mất cả dữ liệu hợp lệ của các nguồn khác. Trong PostgreSQL, sau khi DELETE, phiên bản cũ có thể vẫn cần cho giao dịch đang đọc. VACUUM giúp thu hồi chỗ trống để dùng lại khi có thể. Dung lượng tệp trên ổ đĩa có thể chưa giảm ngay. Trường hợp thứ hai là chính sách lưu trữ cho phép bỏ toàn bộ một tháng. Lúc này em kiểm tra mốc thời gian, xác nhận bản lưu có thể khôi phục rồi tách phân vùng. Sau khi kiểm tra lại em mới xóa hẳn. Việc tách cũng cần khóa, nên em sẽ theo dõi các truy vấn dài đang chạy.

---

## Slide 6 — Truy vấn nào cần chỉ mục nào?

Với câu hỏi đầu, em đã biết muốn xem mã nào và lấy từ đâu. Có thể hình dung chỉ mục như danh sách xếp theo cổ phiếu, trong mỗi cổ phiếu xếp theo nguồn, rồi mới đến ngày. Em tìm đến đầu khoảng ngày và đọc tiếp tới ngày cuối. Nếu ràng buộc duy nhất đã tạo chỉ mục đúng thứ tự thì em dùng luôn. Câu thứ hai lại bắt đầu từ ngày và lấy rất nhiều mã. Chỉ mục trước đó không thuận lợi vì em chưa biết mã nào. Em sẽ thử chỉ mục theo ngày trên phân vùng tháng rồi xem kế hoạch thực thi. Nếu cần đọc phần lớn phân vùng, đọc tuần tự có thể nhanh hơn. Em cũng chỉ lấy những cột cần hiển thị.

---

## Slide 7 — Điều gì dễ chậm khi bảng lớn lên?

Khi số dòng tăng lên, một truy vấn vẫn trả về đúng vài chục dòng nhưng có thể đã đọc rất nhiều dữ liệu để tìm ra chúng. Em sẽ dùng EXPLAIN ANALYZE kèm BUFFERS trên câu SELECT trong môi trường thử để xem hệ thống thực sự đọc ở đâu. Nếu câu truy vấn đọc cả những tháng không liên quan, em kiểm tra điều kiện ngày trước. Với phần ghi, em phân biệt hai tình huống. Nếu nhiều giao dịch cùng sửa một dòng, chúng phải chờ nhau. Nếu các giao dịch ghi những dòng khác nhau mà ổ đĩa đã bận hết, tăng thêm tiến trình chỉ làm hàng đợi dài hơn. Hai tình huống này cần hai cách xử lý khác nhau.

---

## Slide 8 — Kiểm tra phương án trên một tỷ dòng

Để so công bằng, em sẽ giữ nguyên máy, dữ liệu và số người truy cập. Em cần có cả những mã được xem thường xuyên và những tháng cũ ít người đọc. Nếu mọi mã được chọn đều nhau thì có thể bỏ sót tình huống nhiều người cùng xem một mã. Em sẽ ghi riêng thời gian đọc và ghi. Ví dụ, p95 là mốc mà khoảng 95 phần trăm lượt truy vấn hoàn tất trong thời gian đó hoặc nhanh hơn. Con số này giúp thấy những lượt chậm mà giá trị trung bình có thể che mất. Em còn thử ngắt lúc đang nạp rồi đối chiếu từng khóa và giá với tệp đầu vào. Phương án nhanh hơn mà làm mất giá hay ghi trùng thì em loại.

---

## Slide 9 — Khi nào cần giảm tốc độ hoặc dừng thu thập?

Sang câu thứ hai, em giả định mình chỉ thu thập dữ liệu được phép dùng. Trước hết, crawler tìm các trang cần đọc, còn bước trích xuất lấy thông tin như mã, ngày và giá trong từng trang. Cả hai đều có thể gặp lỗi. Ví dụ, trang web có thể cho phép truy cập nhưng giới hạn số lần gọi trong một phút. Em quản lý tốc độ riêng cho mỗi nguồn để một nguồn đang bận không làm dừng tất cả nguồn khác. Nếu máy chủ báo 429 và yêu cầu chờ, em tôn trọng khoảng chờ đó. Nếu không có hướng dẫn, em tăng dần thời gian giữa các lần thử, thêm một khoảng ngẫu nhiên nhỏ để các tiến trình không gọi lại cùng lúc. Nếu là lỗi quyền truy cập, em dừng để xác minh.

---

## Slide 10 — Vì sao 90 lượt lấy giá đều thất bại?

Trong lần thu thập này, em có 90 lượt yêu cầu cho 30 mã. Đây là số lượt gọi, không phải 90 cổ phiếu. Nếu chỉ nhìn bảng kết quả cuối cùng thì tất cả đều giống nhau vì không có dòng nào dùng được. Nhưng khi xem từng nhóm, hướng xử lý khác nhau. Với kết quả rỗng, em sẽ thử một ngày mà mình biết chắc có giao dịch và một mã đang hoạt động để kiểm tra. Với lỗi mã, em xem nguồn có yêu cầu thêm ký hiệu sàn hay dùng tên khác hay không. Với 404, em kiểm tra tài liệu và đường dẫn hiện hành. Còn nếu máy chủ tạm thời không phản hồi, lúc đó mới đáng thử lại sau một khoảng chờ. Các con số là kết quả đã ghi nhận, còn các bước vừa nêu là cách em sẽ chẩn đoán.

---

## Slide 11 — Trang vẫn mở được nhưng lại thiếu giá

Giả sử em nhìn thấy giá trên trình duyệt nhưng khi tải nội dung HTML về lại không có giá nào. Em sẽ kiểm tra xem bảng có xuất hiện sau khi trang tải xong hay không. Nếu có, trình đọc HTML ban đầu chưa nhận được phần dữ liệu cần lấy. Trường hợp khác là bảng đã có đủ nhưng trang vừa thêm một cột. Nếu chương trình cứ lấy cột thứ tư, nó có thể đọc nhầm khối lượng thành giá. Vì vậy em ưu tiên đối chiếu theo tên cột và kiểm tra kiểu dữ liệu. Em giữ một vài trang mẫu có kết quả đã biết để mỗi lần sửa chương trình có thể thử lại. Khi chưa xác định được nguyên nhân, em không tự điền số 0 vào ô giá bị thiếu.

---

## Slide 12 — Nếu chương trình dừng giữa chừng thì sao?

Ví dụ, em đã lấy đến trang 20 thì mạng bị ngắt. Nếu em đánh dấu trang 20 đã xong trước khi ghi dữ liệu, lần sau chương trình có thể bắt đầu ở trang 21 và mất toàn bộ trang 20. Ngược lại, nếu em đã ghi dữ liệu rồi mới bị ngắt trước khi lưu mốc, lần chạy tiếp sẽ đọc lại trang 20. Khóa duy nhất giúp xử lý trường hợp này. Trong chương trình lấy giá hiện có, một mã đã có dữ liệu một phần vẫn có thể bị bỏ qua khi chạy tiếp. Vì vậy điều em đề xuất bổ sung là so các ngày đã có với lịch giao dịch và khoảng thời gian mã còn hoạt động. Khi nguồn thay đổi thứ tự trang, em cũng cần đọc chồng một đoạn rồi loại trùng.

---

## Slide 13 — Làm sao phát hiện thiếu 239 bản tin?

Nếu hôm nay ít hơn 239 bản ghi, em chưa thể kết luận thị trường có ít tin hơn. Em kiểm tra từng nguồn trước. Ở đây nhật ký cho thấy IDX gặp lỗi tạm thời. Để biết bước xử lý có làm mất thêm dữ liệu hay không, em dùng lại đầu vào đã lưu của lần thứ ba và chạy lại mà không gọi trang web. Kết quả vẫn là 2.810 bản ghi và đầu ra khớp với lần đó. Điều này giúp khoanh vùng lỗi. Muốn kiểm tra phần thiếu, em cần lấy lại đúng khoảng thời gian bị lỗi nếu nguồn còn cho phép, sau đó đối chiếu danh sách tin. Hai lần có cùng tổng số vẫn có thể chứa các tin khác nhau. Em chưa xác nhận đã lấy bù đủ 239 bản ghi.

---

## Slide 14 — Hai việc cần kiểm tra trước khi dùng dữ liệu

Với câu đầu, điều em cần biết trước tiên là người dùng thường tìm gì và dữ liệu thay đổi theo cách nào. Trong ví dụ giá cổ phiếu, biết mã và khoảng ngày giúp em giới hạn số dòng phải đọc hoặc sửa. Nếu nhu cầu thay đổi thì em sẽ đo lại trước khi đổi thiết kế. Với câu thứ hai, mỗi lỗi cần một cách xử lý riêng. Sai mã thì sửa cách đối chiếu mã, quá giới hạn thì chờ, thiếu dữ liệu thì xác định phần nào cần lấy bù. Ví dụ 239 bản ghi là lý do em luôn muốn xem kết quả theo từng nguồn. Em xin dừng ở đây và sẵn sàng trao đổi thêm với anh chị.

---
