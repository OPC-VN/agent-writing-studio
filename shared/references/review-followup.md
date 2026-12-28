# Xử lý phiếu khi gọi lại một bước

## Nhận việc

Khi gọi lại `01-context`, `02-draft` hoặc `04-humanize`, kiểm tra thư mục ca trước khi làm.
Nếu có `reading.json` hoặc `critique.json`, mở từng phiếu hiện có. Đọc `open_issues` và
`must_fix` ở phiếu nào có mục đó. Đối chiếu `source_sha256` với bản đã được kiểm.
Nếu bài đã đổi, lần theo việc từ bản cũ sang bản đang sửa. Báo rõ phiếu cũ chưa kiểm bản mới.

**01-context.** Gọi lại khi phiếu còn việc là bổ sung theo phiếu. Giữ hồ sơ cũ và nói rõ việc bổ sung.
Chỉ ngoài trường hợp này, nếu đã có `context.json`, mới hỏi người dùng muốn bổ sung hay dựng lại từ đầu.
Không ghi đè im lặng.

Đối chiếu từng dữ kiện phiếu nêu với câu trả lời đã lưu. Hỏi riêng từng dữ kiện thật sự còn thiếu
căn cứ, kể cả khi đã có `context.json`. Cùng dữ kiện đã được trả lời «chưa có thông tin» thì không
hỏi lại. Báo cần người dùng cung cấp thêm và bản chưa giao được. Ghi dữ kiện và điều kiện dừng theo
[luật phỏng vấn](../../skills/01-context-architect/references/01-brief-interview.md).

**02-draft.** Nhận việc bổ sung dữ kiện đã xác nhận trong `context.json` mà bài chưa có. Nhận cả việc
viết lại luận điểm, căn cứ, cấu trúc hoặc mức mạnh của khẳng định. Chỉ chuyển về bước 01 nếu thiếu căn cứ.
Giữ cổng duyệt dàn ý.

**04-humanize.** Tự sửa chỗ mơ hồ khi có căn cứ, giữ nguyên nghĩa và mọi dữ kiện đã có trong bài.
Đọc `context.json` để đối chiếu khi cần. Ghi từng nhát vào `polish.diff.json`.

Theo `owner` trong ranh giới trên. Việc của `author` chờ người dùng. Mục thiếu `owner` hoặc ghi
sai bước thì chuyển theo nội dung. Thêm dữ kiện thuộc bước 02, kể cả khi phiếu chỉ sang bước 04.
Chưa rõ bước nào thì hỏi để xác định việc.

Báo từng mục theo mã phiếu, mã finding hoặc vị trí. Ghi một trong ba trạng thái **đã sửa** (nêu
bản và chỗ sửa), **cần người dùng trả lời** (nêu câu hỏi), **thuộc bước khác** (nêu bước và việc).
Cùng dữ kiện đã trả lời «chưa có thông tin» thì nêu thông tin cần bổ sung, không lặp câu hỏi.
Còn mục mở thì nói rõ bản chưa sẵn sàng. Đừng báo đi tiếp, kể cả sang giám định hoặc giao.
Nếu đã sửa hết phần mình, báo cần đọc hoặc chấm lại đúng bản. Chỉ phiếu mới xác nhận đã hết việc.

## Lưu phiếu khi kiểm lại

Lệnh giao chỉ đọc `reading.json` và `critique.json` cạnh `review-manifest.json`. Khi kiểm lại:

1. Ghi phiếu mới ở tên riêng chưa tồn tại trong cùng thư mục, như `reading.luot-moi.json` hoặc
   `critique.luot-moi.json`. Ghi `source_sha256` của bản đã kiểm và `layout_data_sha256` cho
   phiếu đọc có khung.
2. Khóa kết quả ở tên riêng đó.
3. Chuyển phiếu cũ vào thư mục lưu theo lượt, như `reviews/luot-cu/reading.json` hoặc
   `reviews/luot-cu/critique.json`. Chọn đích chưa tồn tại để giữ nguyên từng byte. Giữ cả phiếu còn việc.
4. Đổi tên phiếu mới thành tên chuẩn `reading.json` hoặc `critique.json`. Sau đó cập nhật manifest
   theo lượt thật.

`reviews.reading` và `reviews.critique` là
mã SHA-256 của byte gốc hai phiếu mới, khác với mã nội dung bài. Cập nhật mã bài, mã khung nếu có,
số lượt và các việc còn mở theo hồ sơ đã kiểm. Chỉ dùng các phiếu đã khóa của đúng bản.

Còn việc, khác bản, khác khung hoặc hết lượt mà chưa kiểm xong thì dừng giao. Không xóa việc
khỏi phiếu cũ hay dùng mã mới để biến phiếu cũ thành phiếu của bản mới.
