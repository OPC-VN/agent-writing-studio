# Đọc đúng bản sẽ giao

## Soạn khung trước khi khóa phiếu đọc

Chỉ làm bước này với thể loại `administrative` khi bản giao cần khung. Sau bước 04, agent soạn
`layout-data.json` trong thư mục ca từ `context.json`. Tra bảng [Câu hỏi → ô khung](../../../shared/genres/administrative.md#câu-hỏi--ô-khung).
Chỉ dùng câu trả lời có nguồn từ người dùng hoặc tài liệu họ đưa. Câu trả lời có `source: inferred`
hoặc không khai `source` thì hỏi lại. Thiếu dữ kiện thì hỏi, không tự điền.

Theo [khuôn dữ liệu khung](../../../shared/schemas/layout-data.schema.json). Ghi số và ngày bằng chuỗi.
Số dưới 10 có số 0 đứng trước, như `"05"`. Ngày dùng dạng `YYYY-MM-DD`. Nếu số hoặc ngày còn chờ cấp,
ghi `""` ở ô đó. Đây là mẫu công văn với dữ liệu giả:

```json
{
  "document_type": "cong-van",
  "applies": "mandatory",
  "parent_org": null,
  "org": "Trung tâm Đồi Sim",
  "number": "05",
  "symbol": "ĐS-VT",
  "place": "An Bình",
  "date": "",
  "subject": "Lịch sinh hoạt",
  "signer_roles": [],
  "signer_title": "Giám đốc",
  "signer_name": "Lâm Trúc An",
  "addressees": ["Ban Cây Xanh"],
  "recipients": ["Như trên", "Lưu: VT, HC (02)"]
}
```

Chạy `export_docx.py` với `--layout nd30 --layout-data <tệp.json>` để xuất bản xem trước, chưa dùng
`--review`. Đặt tên bản xem trước khác tên bản giao vì lệnh giao không ghi đè. Nếu dòng trong
thân bài trùng chắc chắn với khung, lệnh dừng và chỉ số dòng. Nếu dòng giống khung nằm trong một
câu của thân bài, lệnh chỉ nhắc và vẫn xuất. Người đọc phải xem lại dòng được nhắc. Sửa lỗi khung
trước khi mời người đọc.

Đưa cả bản cuối và tệp khung cho người đọc. Khi khóa, ghi cùng một `layout_data_sha256` vào
`reading.json` và `review-manifest.json`. Tính mã SHA-256 trên byte gốc của tệp khung. Đổi khung
sau khi khóa thì đọc duyệt lại và lập hồ sơ phiên bản mới.

## Đọc và khóa phiếu

Trước khi mở số đo, bản khai, nhật ký hay ý kiến cũ, người đọc độc lập nhận đúng bản cuối, đối tượng đọc và thể loại. Yêu cầu họ diễn đạt lại điều người đọc phải quyết định, chỉ ra chỗ cần đoán, điều còn thiếu và giới hạn của dẫn chứng. Gắn vị trí và lý do khi giữ hoặc sửa các cụm lặp. Khóa bản đọc rồi mới đối chiếu.

Khóa phiếu `reading.json` của bản cuối trước khi giám định. Không ghi đè phiếu đã khóa. Bước 05 lưu nhãn câu và giới hạn riêng ở `forensic-reading.json`. Ghi `blind` đúng sự thật, `summary`, `reader_decision`, `open_issues` và `source_sha256` tính trên Markdown chuẩn hóa xuống dòng LF. Không ghi đã đọc độc lập nếu chỉ kiểm định dạng. Đổi nội dung thì đọc lại và lưu phiếu trong hồ sơ phiên bản mới. Nếu chỉ đổi phông chữ, kiểm Word và mã tệp mới. Ghi riêng độ dễ hiểu, độ tin cậy nguồn và lời khai đóng góp. Không dùng điểm nhận diện tác giả làm điều kiện xuất bản.
