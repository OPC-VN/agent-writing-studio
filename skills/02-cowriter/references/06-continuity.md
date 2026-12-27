# Từ dàn ý đến bản giao

Lưu dàn ý đã duyệt trong thư mục ca. Đổi luận đề hoặc quyết định xin duyệt thì xin duyệt lại. Khi sửa câu không đổi mục đích, giữ tham chiếu và ghi rõ thay đổi.

Mỗi mục có một câu mô tả điều độc giả hiểu thêm. Gộp những mục chỉ lặp lại câu hỏi cũ. Chuyển mục bằng chi tiết làm phát sinh vấn đề tiếp theo. Chỉ giữ danh sách giúp tra cứu hay thao tác. Khi trở lại ví dụ mở bài, thêm phép thử hoặc quyết định mới. Đừng chốt bằng một khẳng định về điều người học đã hiểu nếu chỉ quan sát được thao tác.

- `author-only` giữ nguyên cả tiêu đề, chú thích, bảng và liên kết. Để riêng nhận xét. Bỏ qua bước viết mới và bước sửa câu. Ghi mã tệp gốc, hồ sơ khai nguyên văn và phạm vi hỗ trợ. Đừng suy đoán lịch sử trước khi nhận tệp. Ghi `draft.meta.json` với `writing_mode: "author-only"`, mảng câu máy rỗng, không khai `structure_id` hay `outline_approved`. Chỉ khai vậy khi tác giả xác nhận không câu nào do máy viết hay sửa; có câu máy thì dùng `co-writing` hoặc `ai-drafting`; chưa rõ thì hỏi. `model.name` ghi mô hình lập hồ sơ này; tên ở đó không có nghĩa là mô hình đã viết hay sửa câu nào.
  Trước khi giao Word, hỏi tác giả xác nhận không câu nào do máy viết hay sửa trên đúng bản cuối. Sau khi có lời xác nhận, ghi `author_confirmation` trong `review-manifest.json` với `no_machine_written_or_edited_sentences: true` và `source_sha256` của bản đó. Agent không xác nhận thay. Đổi nội dung thì hỏi lại.
- `co-writing` ghi vai trò từng câu, kể cả người sửa câu máy và máy sửa câu người.
- `ai-drafting` ghi đầy đủ câu máy viết. Không chuyển sang người viết khi tác giả chỉ duyệt.

Nếu đổi nghĩa, chuyển lại vòng viết rồi kiểm đúng phiên bản trong số lượt phản biện đã duyệt (`review_limit` của `review-manifest.json`). Giữ lượt cuối cho bản giao. Hết lượt mà còn lỗi thì ghi rõ bản chưa kiểm.

Ví dụ giả định phải ghi là giả định và gọi người theo vai («người phụ trách»); không đặt tên riêng hay nguồn ngoài chất liệu; con số giả định phải có nhãn ngay cạnh. Hư cấu theo `§4` của hồ sơ thể loại.
