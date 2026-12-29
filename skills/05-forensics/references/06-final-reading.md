# Đọc đúng bản sẽ giao

## Soạn khung trước khi khóa phiếu đọc

Chỉ làm bước này với thể loại `administrative` khi bản giao cần khung. Sau bước 04, agent soạn
`layout-data.json` trong thư mục ca từ `context.json`. Tra bảng [Câu hỏi → ô khung](../../../shared/genres/administrative.md#câu-hỏi--ô-khung).
Chỉ dùng câu trả lời có nguồn từ người dùng hoặc tài liệu họ đưa. Câu trả lời có `source: inferred`
hoặc không khai `source` thì chưa dùng được. Xử lý dữ kiện thiếu hoặc chưa xác nhận theo
[luật phỏng vấn](../../01-context-architect/references/01-brief-interview.md#luật-số-một-không-viết-gì-trước-khi-đủ).
Chỉ ghi dữ kiện có căn cứ, không tự điền.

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

Thay các chỗ giữ chỗ bằng đường dẫn của ca rồi chạy lệnh xuất bản xem trước:

```bash
python "<gốc_plugin>/shared/scripts/export_docx.py" "<bản-cuối.md>" --layout nd30 --layout-data "<tệp-khung.json>" --out "<đích-xem-trước.docx>"
```

Bước này chưa dùng `--review`. Đặt tên bản xem trước khác tên bản giao vì lệnh giao không ghi đè.

Nếu lệnh xác định dòng trùng với khung, lệnh dừng và chỉ số dòng. Với dòng giống ô khung như chức
vụ người ký, lệnh chỉ nhắc và vẫn xuất khi nhận ra dòng đó thuộc cùng một câu. Trong một đoạn văn
thường, lệnh nhận ra điều đó nếu dòng sau bắt đầu bằng chữ thường hoặc nếu dòng trước chưa kết thúc
bằng `.`, `!`, `?` hay `…`. Người đọc phải xem lại dòng được nhắc.

Ví dụ, viết `Giám đốc` trên một dòng và `chịu trách nhiệm tổ chức buổi sinh hoạt.` ở dòng kế tiếp.
Lệnh chỉ nhắc vì dòng sau bắt đầu bằng chữ thường. Nếu dòng sau là `Trung tâm Đồi Sim chịu trách nhiệm
tổ chức buổi sinh hoạt.`, lệnh dừng dù hai dòng cùng câu vì dòng sau bắt đầu bằng tên riêng viết hoa.
Để xuất, viết liền thành `Giám đốc Trung tâm Đồi Sim chịu trách nhiệm tổ chức buổi sinh hoạt.`
Sửa lỗi khung trước khi mời người đọc.

Đưa cả bản cuối và tệp khung cho người đọc. Khi khóa, ghi `layout_data_sha256` vào phiếu đọc.
Chép cùng mã vào `review-manifest.json` sau khi đặt phiếu ở tên chuẩn. Tính mã SHA-256 trên byte gốc của tệp khung. Đổi khung
sau khi khóa thì đọc duyệt lại và lập hồ sơ phiên bản mới.

## Đọc và khóa phiếu

Nếu đối tượng đọc lấy từ chân dung, lọc `unconfirmed_fields` theo
[luật dùng chân dung](../../01-context-architect/references/01-brief-interview.md#dùng-chân-dung).
Người đọc nhận phần có căn cứ và ghi các khóa đã bỏ qua vào giới hạn của phiếu.

Trước khi mở số đo, bản khai, nhật ký hay ý kiến cũ, người đọc độc lập nhận đúng bản cuối, đối tượng đọc và thể loại. Yêu cầu họ diễn đạt lại điều người đọc phải quyết định, chỉ ra chỗ cần đoán, điều còn thiếu và giới hạn của dẫn chứng. Gắn vị trí và lý do khi giữ hoặc sửa các cụm lặp. Khóa bản đọc rồi mới đối chiếu.

Khóa phiếu `reading.json` của bản cuối trước khi giám định. Không ghi đè phiếu đã khóa. Bước 05 lưu nhãn câu và giới hạn riêng ở `forensic-reading.json`. Ghi `blind` đúng sự thật, `summary`, `reader_decision`, `open_issues` và `source_sha256` tính trên Markdown chuẩn hóa xuống dòng LF. Không ghi đã đọc độc lập nếu chỉ kiểm định dạng. Đổi nội dung thì đọc lại theo [cách lưu phiếu](../../../shared/references/review-followup.md#lưu-phiếu-khi-kiểm-lại). Nếu chỉ đổi phông chữ, kiểm Word và mã tệp mới. Ghi riêng độ dễ hiểu, độ tin cậy nguồn và lời khai đóng góp. Không dùng điểm nhận diện tác giả làm điều kiện xuất bản.
