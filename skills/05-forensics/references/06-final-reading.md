# Đọc đúng bản sẽ giao

## Soạn khung trước khi khóa phiếu đọc

Chỉ làm bước này với thể loại `administrative` khi bản giao cần khung. Sau bước 04, agent soạn
`layout-data.json` trong thư mục ca từ `context.json`. Tra bảng [Câu hỏi → ô khung](../../../shared/genres/administrative.md#câu-hỏi--ô-khung).
Chỉ dùng câu trả lời có nguồn từ người dùng hoặc tài liệu họ đưa. Câu trả lời có `source: inferred`
hoặc không khai `source` thì hỏi lại. Thiếu dữ kiện thì hỏi, không tự điền.

Chạy `export_docx.py` với `--layout nd30 --layout-data <tệp.json>` để xuất bản xem trước, chưa dùng
`--review`. Sửa lỗi khung trước khi mời người đọc. Nếu thân bài lặp thông tin do khung in, lệnh sẽ
dừng và chỉ dòng trùng, kể cả khi xem trước.

Đưa người đọc bản cuối cùng với tệp khung. Khi khóa, ghi cùng một `layout_data_sha256` vào
`reading.json` và `review-manifest.json`. Tính mã SHA-256 trên byte gốc của tệp khung. Đổi khung
sau khi khóa thì đọc duyệt lại và lập hồ sơ phiên bản mới.

## Đọc và khóa phiếu

Trước khi mở số đo, bản khai, nhật ký hay ý kiến cũ, người đọc độc lập nhận đúng bản cuối, đối tượng đọc và thể loại. Yêu cầu họ diễn đạt lại điều người đọc phải quyết định, chỉ ra chỗ cần đoán, điều còn thiếu và giới hạn của dẫn chứng. Gắn vị trí và lý do khi giữ hoặc sửa các cụm lặp. Khóa bản đọc rồi mới đối chiếu.

Khóa phiếu `reading.json` của bản cuối trước khi giám định. Không ghi đè phiếu đã khóa. Bước 05 lưu nhãn câu và giới hạn riêng ở `forensic-reading.json`. Ghi `blind` đúng sự thật, `summary`, `reader_decision`, `open_issues` và `source_sha256` tính trên Markdown chuẩn hóa xuống dòng LF. Không ghi đã đọc độc lập nếu chỉ kiểm định dạng. Đổi nội dung thì đọc lại và lưu phiếu trong hồ sơ phiên bản mới. Nếu chỉ đổi phông chữ, kiểm Word và mã tệp mới. Ghi riêng độ dễ hiểu, độ tin cậy nguồn và lời khai đóng góp. Không dùng điểm nhận diện tác giả làm điều kiện xuất bản.
