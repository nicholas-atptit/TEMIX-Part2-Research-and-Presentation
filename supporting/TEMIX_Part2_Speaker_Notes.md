# TEMIX Part 2 — Lời trình bày

## Slide 1 — Dữ liệu chứng khoán từ nhiều thị trường

Em chào anh chị, em là Lương Minh Quân. Trong lúc làm nghiên cứu, em cần ghép dữ liệu giá từ nhiều thị trường. Có lần em gặp hai công ty cùng dùng mã SCC. Nếu chỉ nhìn mã và ngày giao dịch, em rất dễ coi hai dòng giá là một. Em xin bắt đầu từ ví dụ đó, rồi nói về cách em lưu dữ liệu và những lần việc thu thập gặp lỗi.

---

## Slide 2 — Em dùng dữ liệu giá để làm gì?

Khi cần xem lại giá một cổ phiếu, em thường bắt đầu bằng hai thông tin là mã và ngày. Cách này khá thuận tiện khi chỉ làm việc với một sàn. Đến lúc ghép dữ liệu từ năm thị trường, em phát hiện có những mã xuất hiện ở nhiều nơi. Trước khi tính lợi suất, em phải xem hai dòng đó có thực sự nói về cùng một công ty hay không.

---

## Slide 3 — Một mã SCC, hai công ty

Giả sử em lọc mã SCC trong cùng một ngày và thấy hai mức giá. Nếu em giữ dòng mới nhất rồi xóa dòng còn lại thì em sẽ mất dữ liệu của một công ty. Trong bộ dữ liệu hiện tại, hai dòng vẫn còn vì đến từ hai nguồn khác nhau. Nhưng một nguồn có thể cung cấp dữ liệu cho nhiều sàn. Vì thế em muốn bổ sung thị trường vào bộ thông tin dùng để nhận diện mỗi dòng trong VSEF. Phần này em chưa triển khai.

---

## Slide 4 — MarketLab phân biệt hai cổ phiếu thế nào?

Ở đây em chuyển sang MarketLab, đồ án em làm với SQL Server. Khi thêm một cổ phiếu, cơ sở dữ liệu kiểm tra cặp thị trường và mã giao dịch. Nếu mã giống nhau nhưng thị trường khác nhau thì vẫn có thể tạo hai bản ghi riêng. Sau đó em dùng mã nội bộ để nối cổ phiếu với giá. Cách này giúp em tránh phải đoán xem SCC thuộc công ty nào mỗi lần xem lại dữ liệu.

---

## Slide 5 — Nạp cùng một tệp hai lần thì sao?

Ví dụ em đang nhập giá cuối ngày thì quá trình bị gián đoạn. Em có thể phải chạy lại từ đầu. Với dòng đã có, em kiểm tra xem giá trị có khớp không. Nếu khớp thì bỏ qua. Nếu khác, em cần mở lại nguồn để xem đây là giá đã điều chỉnh hay em chọn nhầm dữ liệu. Chỉ biết một dòng đã tồn tại thì chưa đủ để quyết định có nên thay nó hay không.

---

## Slide 6 — Khi danh sách cổ phiếu thay đổi

Giả sử một cổ phiếu mới vào rổ trong năm nay. Nếu lấy danh sách hôm nay để phân tích năm trước, em sẽ đưa cả cổ phiếu đó vào một giai đoạn mà nó chưa thuộc rổ. Vì vậy em giữ lại mốc bắt đầu và kết thúc của từng lần tham gia. Khi cần dựng lại danh sách ở một ngày cụ thể, em kiểm tra xem ngày đó có nằm trong khoảng này hay không.

---

## Slide 7 — Nếu bảng giá có một tỷ dòng

Với câu hỏi một tỷ dòng, trước hết em cần biết mọi người hay tra giá của một mã hay lấy cả thị trường trong một ngày. Hai cách tra này có thể cần hai chỉ mục khác nhau. Em sẽ thử nạp từng lô và đo cả thời gian ghi lẫn thời gian đọc. Khi sửa giá, em sẽ kiểm tra xem các lượt ghi khác phải chờ bao lâu. Nếu được phép xóa trọn một tháng, em có thể tách dữ liệu theo tháng. Nếu chỉ xóa một số mã thì em phải lọc đúng từng dòng. Em chưa có số đo ở quy mô này.

---

## Slide 8 — Em sẽ thử với những truy vấn nào?

Em lấy lại ví dụ SCC. Với yêu cầu đầu, em đã biết chính xác cổ phiếu nào và chỉ cần tìm trong một khoảng ngày. Với yêu cầu thứ hai, em biết ngày nhưng cần đọc rất nhiều mã. Em sẽ chạy cả hai trên cùng bộ dữ liệu, xem cơ sở dữ liệu phải đọc bao nhiêu dòng và mất bao lâu. Sau đó em thử nhập thêm một lô giá. Vì mỗi lần ghi còn phải cập nhật chỉ mục, em muốn biết phần tra cứu nhanh hơn có đáng với phần thời gian ghi tăng lên hay không.

---

## Slide 9 — 90 lần lấy giá, không có dòng nào dùng được

Đến đây em chuyển sang chuyện thu thập dữ liệu. Có lần em thử lấy giá của 30 mã ở Philippines. Sau 90 lượt, em vẫn chưa có dòng nào dùng được. Em tách kết quả ra để xem vướng ở đâu. Với mã không khớp, em cần xem lại cách nguồn viết mã. Với lỗi 404, em cần kiểm tra lại địa chỉ. Còn khi nguồn trả về rỗng, chỉ từ đó em chưa thể kết luận hôm ấy cổ phiếu không giao dịch.

---

## Slide 10 — Vì sao lần sau lại thiếu 239 bản tin?

Giả sử em dùng số tin hằng ngày làm một biến trong nghiên cứu. Khi thấy số tin giảm, em rất dễ nghĩ hôm đó thị trường ít thông tin hơn. Nhưng ở đây, khi so từng nguồn giữa các lần chạy, em thấy phần chênh lệch đến từ IDX. Em đánh dấu lần chạy này để khi dùng lại dữ liệu, em biết cần kiểm tra độ đầy đủ trước khi so sánh.

---

## Slide 11 — Kiểm tra lại bằng dữ liệu đã lưu

Nếu em gọi lại trang web ngay, dữ liệu trên đó có thể đã thay đổi. Lúc ấy em khó biết kết quả khác đi do nguồn hay do chương trình. Vì vậy em dùng đúng phần dữ liệu đã lưu của lần thứ ba rồi xử lý lại. Kết quả khớp cả số dòng lẫn mã kiểm tra nội dung. Điều em xác nhận được là chương trình tạo lại cùng kết quả từ cùng đầu vào. Muốn có phần tin còn thiếu, em vẫn cần thu thập bổ sung từ nguồn.

---

## Slide 12 — Em đã chạy thử trên AWS như thế nào?

Trong đồ án này, em muốn biết từ lúc nguồn phát dữ liệu đến khi dữ liệu được lưu lại thì mất bao lâu. Em đo từng sự kiện trong một phiên chiều. Nếu hình dung có 100 sự kiện thì khoảng 95 sự kiện được lưu trong vòng 5,75 giây. Một số sự kiện vẫn có thể chậm hơn. Em đã gỡ tài nguyên sau khi hoàn thành đồ án nên đây là kết quả đo tại thời điểm đó.

---

## Slide 13 — Điều gì xảy ra khi mất kết nối?

Khi kết nối trở lại, có hai việc em quan tâm. Một là liệu hệ thống có ghi lại những gì đã lưu rồi không. Hai là trong lúc ngắt có bản ghi nào bị bỏ lỡ không. Lần thử này em kiểm tra được việc ghi trùng. Để trả lời câu thứ hai, em sẽ cần một danh sách sự kiện đầy đủ từ nguồn trong cùng khoảng thời gian rồi so từng sự kiện với dữ liệu đã lưu.

---

## Slide 14 — Hai điều em rút ra khi làm dữ liệu

Nếu tóm lại bằng hai ví dụ, mã SCC cho em thấy mình có thể làm mất một công ty chỉ vì gộp nhầm hai dòng. Còn 239 bản tin bị thiếu cho em thấy một lỗi thu thập có thể làm thay đổi cách mình hiểu thị trường. Đó là lý do khi làm nghiên cứu em luôn muốn có thể quay lại kiểm tra dữ liệu đầu vào. Em cảm ơn anh chị đã lắng nghe và em xin nhận câu hỏi.

---
