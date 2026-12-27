# Mẫu báo cáo và cách sửa

Đã có `evidence.json`: chạy `python "<gốc_plugin>/skills/05-forensics/scripts/report.py" <ca>/evidence.json --out <ca>/report.md`
(cần `jsonschema`), rồi bổ sung phần còn thiếu ở mục 5.

Ngoại lệ: chưa có người thật tra nguồn thì KHÔNG tự ghi `checked_by_human: true`: ghi `status` đúng kết quả đã tra
(`not_found`, `ambiguous`, `service_unavailable`); chưa tra thì bỏ mục đó khỏi `citations[]` và ghi vào giới hạn.
Hạ nhãn theo S (chưa có hồ sơ hiệu chỉnh thì `insufficient_calibration`). Chỉ ghi `true` khi người dùng nói rõ ai
đã tra nguồn nào. Viết tay cũng không dùng `verified_fabrication` khi chưa có mục nguồn đã người kiểm.

Không chạy được thì viết theo mẫu dưới. `report.py` từ chối thì sửa `evidence.json` theo lời từ chối, không viết tay
bảng S/C để thay. Ở `audit`, chèn mục đối chiếu lên đầu và ghi ngay cạnh S/C: điểm mù, không dùng để phán xét.

## 1. Khối kết quả đầu báo cáo

```markdown
# REVIEW DẤU HIỆU AI TRONG VĂN BẢN

**Tài liệu:** ... · **Thể loại:** ... · **Chế độ đo:** agent_read | agent_plus_optional_counts

## Đối chiếu bản tự khai (chỉ chế độ `audit`; S/C mù ghi sau, không dùng để phán xét)

Số câu: ... · đã khai: ... · ID không có hoặc trùng: ... · trích không khớp: ...
Số câu «chưa khai»: ... (liệt kê từng câu)
Số câu «chưa đối chiếu được»: ... (liệt kê từng câu; sổ sửa có thể thiếu)

| Chỉ số | Kết quả | Khoảng vận hành | Cách đọc |
|---|---:|---:|---|
| S — Điểm nghi vấn | 58/100 | 33–83, chưa hiệu chỉnh | Mức ưu tiên xem lại, không phải xác suất AI |
| C — Tỷ lệ nội dung mang dấu hiệu AI | 17,5% | 7,5–27,5%, chưa hiệu chỉnh | Độ phủ có trọng số của NOTE/FLAG |

**Nhãn:** `worth_reviewing` · **Khuyến nghị:** đọc lại các đoạn F02, F04 trong ngữ cảnh; chưa thông báo tác giả.
```

Chế độ `audit` giữ mục đối chiếu ở đầu, kể cả khi báo cáo do `report.py` dựng: còn câu chưa đối chiếu thì không
kết luận «khớp». ID không có hoặc trùng, hay trích không khớp, cũng không kết luận «khớp». Câu chưa khai: `co-writing`, `author-only`: bản tự khai coi câu đó do người viết,
liệt kê trung tính. `ai-drafting`: ghi «có thể khai thiếu, cần tác giả xác nhận» (hỏi để bổ sung bản tự khai, không phải vì điểm), không kết luận «khớp». Không ghi
`writing_mode`: xem `context.json`; vẫn không có thì ghi «chưa rõ cách viết, cần hỏi tác giả» (hỏi để bổ sung bản tự khai, không phải vì điểm), không kết luận «khớp».
Cả ba đều không suy ra máy viết.

Luôn ghi công thức đếm C ngay dưới bảng, ví dụ: `6 FLAG + 9 NOTE / 55 câu hợp lệ`.

`insufficient_calibration`: bỏ bảng S/C, dòng đếm và khuyến nghị; ghi lý do chưa tính.

`insufficient_evidence`: không điểm, không nhận xét, 0 câu hỏi.

## 2. Finding bắt buộc

Dùng mẫu ở mục 4. Mỗi finding phải đứng độc lập: người đọc nhìn vào phải biết lỗi nằm ở đâu, vì sao và sửa thế nào.

## 3. Bản đồ lỗi → cách khắc phục

| Lỗi | Không nên | Nên làm |
|---|---|---|
| Câu đệm/rỗng | Thay bằng một câu đệm “hay hơn” | Xóa; hoặc thêm chủ thể, hành động, dữ kiện cụ thể |
| Danh từ hóa dày | Thay đồng nghĩa từng từ | Đưa người/vật thật về làm chủ ngữ, chuyển danh từ thành động từ |
| Khuôn `không chỉ X mà còn Y` lặp | Đổi toàn bộ sang một khuôn mới | Giữ một lần có tác dụng; các lần khác viết quan hệ trực tiếp |
| Gloss tiếng Anh dày | Xóa sạch thuật ngữ nghề | Giữ lần đầu của thuật ngữ cần thiết; bỏ các lần chú giải thừa |
| Nguồn mơ hồ | Viết “theo nhiều nghiên cứu” | Ghi tác giả/tổ chức, năm, phạm vi và liên kết hoặc số hiệu |
| Số liệu không nguồn | Làm tròn hoặc xóa đơn vị | Trưng nguồn; nếu không có, bỏ con số hoặc chuyển thành nhận định định tính rõ giới hạn |
| Đoạn quá cân đối | Cố chèn câu ngắn ngẫu nhiên | Tổ chức theo độ quan trọng thật; cho mỗi ý độ dài đúng với lượng bằng chứng |
| Giọng đổi giữa các phần | Làm phẳng cả bài thành một giọng “chuẩn” | Chọn baseline của tác giả, sửa riêng các khối lệch giọng |
| Thiếu chuẩn thể loại | Thêm câu chung chung cho đủ mục | Bổ sung bằng chứng/chi tiết **có thật** mà người trong nghề thực sự cần |
| Kết luận recap máy móc | Dùng cụm “Tóm lại” khác | Chốt một hệ quả, quyết định hoặc câu hỏi còn mở; nếu không có gì mới thì cắt |

## 4. Mẫu finding chi tiết

```markdown
### F03 — Câu đệm khái quát, thiếu chủ thể (G2 · vừa)

- **Vị trí:** Mục 2.1, đoạn 4
- **Trích dẫn:** “Trong bối cảnh chuyển đổi số diễn ra mạnh mẽ, việc ứng dụng AI đóng vai trò then chốt…”
- **Dấu hiệu:** ba cụm nhấn mạnh chồng nhau; không nêu ai làm gì; bỏ phần đệm thì mệnh đề còn rất ít thông tin.
- **Phản chứng:** đây có thể là câu mở đoạn theo văn nghị luận được dạy ở Việt Nam.
- **Cách sửa:** nêu chủ thể và hành động cụ thể, ví dụ “Từ học kỳ II/2026, tổ bộ môn dùng AI để phản hồi bản nháp…”
- **Câu hỏi xác minh:** “Ở đơn vị của tác giả, ai đã dùng AI cho công việc nào và kết quả đo bằng gì?”
```

## 5. Kết thúc báo cáo

Luôn có:

1. Câu hỏi về nhận xét mạnh nhất: tối đa 5 câu, 0 câu khi không có nhận xét đứng vững. Chỉ `priority_check`, `verified_fabrication` hỏi tác giả; mức khác là câu tự kiểm, chưa gửi tác giả.
2. Danh sách số liệu/nguồn cần trưng ra.
3. Dấu hiệu ngược lại, có lợi cho tác giả.
4. Giới hạn: thể loại, OCR, thiếu writer profile, chưa có fixtures, xung đột model nếu có.
5. Khuyến nghị theo mức, hành động rẻ và đảo ngược được trước: `priority_check`, `verified_fabrication` thì hỏi tác giả, kiểm nguồn, xem bản nháp; `low_signal`, `worth_reviewing` chỉ đọc lại trong ngữ cảnh, chưa thông báo tác giả, `low_signal` không lưu hồ sơ nghi vấn; `insufficient_evidence`, `insufficient_calibration` không yêu cầu hỏi tác giả; không kết tội.
