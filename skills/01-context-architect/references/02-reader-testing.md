# Reader testing — giả lập độc giả đọc dàn ý

Nguồn phương pháp: bộ luật của studio; sổ xưởng (ngoài repo).

Dựng độc giả từ `shared/writers/audience.schema.json`, cho họ đọc dàn ý, thu về **đúng ba câu hỏi họ sẽ hỏi**.

Chạy khi đã có `context.json` và một dàn ý (trục 2 sinh tầng 1–2). Chạy **trước** khi viết prose:
sửa dàn ý tốn vài phút, sửa bài đã viết tốn cả buổi.

## Cách chạy

**Bước 1 — nạp chân dung, không nạp ý đồ tác giả.** Đọc `audience` trong `context.json`. **Không**
đọc `intent.thesis_one_sentence` trước khi ra câu hỏi. Biết trước luận đề thì sẽ sinh ra những câu
mà luận đề trả lời được — bài kiểm tự nghiệm đúng, và vô giá trị. Đây là biến thể của luật chấm mù ở
trục 3.

**Bước 2 — đọc dàn ý một lượt, đúng kênh của độc giả.** `reading_channel` và `time_budget_minutes`
là ràng buộc thật: người đọc trên điện thoại giữa hai cuộc họp không đọc tới mục 7. Đọc tới đâu hết
thời gian thì ghi lại mốc đó.

**Bước 3 — ba câu hỏi, mỗi câu neo vào một trường.** Sinh câu hỏi từ chân dung, không từ cảm giác:

| Câu hỏi bật ra từ | Dạng câu hỏi |
|---|---|
| `does_not_know` gặp thuật ngữ chưa chú | "Chỗ này nghĩa là gì?" |
| `pains` không được mục nào chạm tới | "Vậy tôi phải làm gì với trường hợp của tôi?" |
| `evidence_bar` cao hơn bằng chứng dàn ý đang có | "Con số này lấy ở đâu?" |
| `prior_beliefs` ngược với một mục | "Tôi nghe ngược lại, sao lại thế?" |
| `expectations` chưa mục nào đáp | "Bài này trả lời được câu tôi cần chưa?" |

**Bước 4 — chấm mốc bỏ đọc.** Với từng mục trong `drop_off_triggers`, trả lời có/không kèm vị trí
trong dàn ý. Đây là phần kiểm được, không phải cảm nhận.

**Bước 5 — ghi vào `context.json`.** Ba câu hỏi và các mốc bỏ đọc đi vào `constraints[]` dạng phát
biểu ("phải giải thích X trước khi dùng", "phải có số có nguồn trong ba đoạn đầu"), hoặc vào
`intent.unresolved[]` nếu chúng cho thấy bối cảnh còn thiếu. Reader testing **không sửa dàn ý** — nó
chỉ báo cáo; sửa là việc của người viết cùng trục 2.

## Cấm

- **Không bịa độc giả.** Chân dung `source: inferred` phải được người dùng xác nhận trước, đúng luật
  của `answers[].source`.
- **Không biến câu hỏi độc giả thành lệnh phải sửa.** Chúng là dữ liệu cho người viết cân nhắc; có
  câu hỏi đúng mà vẫn không sửa là lựa chọn hợp lệ, miễn ghi lại lý do.
- **Không dùng reader testing để chấm bài.** Chấm là trục 3, có barem và có bằng chứng trích được.
- **Không suy ra chân dung từ chính bài đang viết.** Suy ngược như vậy chỉ khẳng định lại bài.
