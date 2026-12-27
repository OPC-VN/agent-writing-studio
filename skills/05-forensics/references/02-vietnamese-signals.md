# Tín hiệu tiếng Việt — ý nghĩa từng con số `counters.py` xuất ra

```bash
python "<gốc_plugin>/skills/05-forensics/scripts/counters.py" <file>
```

Mọi ngưỡng dưới đây là **mốc tham chiếu thực đo**, không phải hằng số thiêng. Chúng đến từ 3 văn bản
trong một ca (n rất nhỏ) — dùng để định hướng, và **phải được thay bằng phân bố của chính
cohort bạn** khi có đủ 30+ bài mốc.

---

## Cái gì vỡ khi văn bản là tiếng Việt

**Tách từ.** Khoảng trắng tiếng Việt ngăn **âm tiết**, không ngăn **từ**. *"Trí tuệ nhân tạo"* là
4 âm tiết nhưng 1 đơn vị từ vựng. Mọi chỉ số dựa trên đếm từ — TTR, MTLD, biến thiên độ dài câu —
**sai hệ thống** nếu tokenizer tách theo khoảng trắng.

→ `underthesea.word_tokenize` phải đứng trước mọi phép đo lexical. Nếu chưa cài, `counters.py`
báo cờ `tokenizer: syllable` và mọi chỉ số lexical bị hạ độ tin cậy.

**TTR lệch theo độ dài.** Văn bản càng dài TTR càng giảm. Cùng một tác giả bị phạt chỉ vì viết dài hơn.
→ Dùng **MATTR-100** hoặc **MTLD**, không dùng TTR trần.

**Đừng dịch sang tiếng Anh rồi chấm.** Dịch máy làm phẳng văn phong, xoá tín hiệu gốc, và thêm dấu vân
tay của chính hệ dịch. Detector cuối cùng phát hiện *bản dịch*, không phát hiện *AI*.

---

## Bảng mốc tham chiếu

| Chỉ số | AI thuần | Người (một bài chính luận chuyên nghiệp) | Bài nghi vấn (một bài) | Đọc thế nào |
|---|---|---|---|---|
| **Gloss tiếng Anh /1000 âm tiết** | — | **0,26** | **5,79** | Chênh giữa hai bài, chưa đủ mẫu; chỉ để đọc lại ngữ cảnh. Bậc điểm ở `docs/SCORING.md`, chưa hiệu chuẩn |
| **Lặp cùng một khuôn tu từ** | — | — | **7 lần / 18k ký tự** | Đo trên một bài chưa rõ ai viết; ≥5 lần cùng khuôn thì đọc lại |
| **Con số /1000 âm tiết** | — | 8,04 | **18,63** | Chỉ đáng ngờ khi kèm **tỷ lệ có nguồn thấp** |
| **Tỷ lệ số liệu có nguồn** (`sourced_ratio`) | 0,0%¹ | **93,9%** | ~20% | ⚠️ Đọc mục dưới trước khi tin |
| **Trích kinh điển / văn bản có số hiệu** | — | **15 lượt** | **2 lượt** | Mức am hiểu thể loại, đo trên hai bài; không nói nguồn gốc |
| **Cliché /1000 âm tiết** | 13,53¹ | 1,04 | 0,50 | ⚠️ **Yếu và dễ báo oan.** Người > nghi vấn ở đây |
| **CV độ dài câu** | 0,215 | 0,542 | 0,460 | Thấp = phẳng. <0,25 đáng chú ý |
| **MATTR-100** | 0,865² | 0,823² | 0,851² | ⚠️ **Không phân biệt được.** Giữ để tham khảo, không tính điểm |

Cột «Người» và «Bài nghi vấn» mỗi cột chỉ một bài; bài nghi vấn chưa rõ ai viết. Chưa đủ để nói mức nào là của máy.

⚠️ `sourced_ratio` là thước dễ báo oan nhất: 93,9% đo trên một bài hội thảo, 0,0% trên mẫu tự tạo (chưa rõ cỡ mẫu),
không phải corpus. Script cho một con số thừa nguồn từ tối đa 2 câu trước (`SOURCE_CARRY=2`, chọn tay từ
**một** ca, cần fixture để hiệu chuẩn); câu bình luận số đã dẫn ở xa hơn vẫn bị tính là thiếu nguồn. Mỗi lần
siết một quy tắc để chống một lỗi phải chạy lại trên **văn bản tốt** xem có báo oan chiều ngược không. Với
thể loại học thuật, **agent đọc trước, script kiểm sau** — không phải ngược lại.

¹ Mẫu AI do chính agent sinh ra và **cố ý nhồi cliché** → con số này một phần tự chứng minh, không khách quan.

² ⚠️ **Ba giá trị MATTR này đo ở mức ÂM TIẾT** (lúc đo chưa cài `underthesea`). Sau khi cài, `counters.py`
mặc định đo ở mức **TỪ** và cho giá trị khác: bài nghi vấn 0,851 → **0,8128**. Cùng văn bản đó,
3.972 âm tiết chỉ là **2.699 từ** — chênh **32%**. ⇒ **Không so MATTR đo bằng hai tokenizer khác nhau.**
Kiểm trường `size.tokenizer` trong `counters.json` trước khi so bất kỳ chỉ số lexical nào.
Các mốc âm tiết ở trên cần đo lại toàn bộ ở mức từ trước khi dùng làm chuẩn.

---

## Nhóm tín hiệu và trần điểm

Trần và cách giảm điểm nằm ở [bảng điểm](09-agent-first-scoring.md). **G5 · Lắp ráp** *không tính điểm* —
chỉ để hỏi; **G6 · File** *không tính điểm* — ghi nhận.

---

## Tín hiệu không dùng để buộc tội

**Vị trí dấu thanh kiểu cũ/mới** (`hòa` vs `hoà`, `thúy` vs `thuý`): **Trạng thái: chưa kiểm chứng đủ.** Trong ca đã đo, tỷ lệ
kiểu cũ/mới là 1/11, n=1. Chỉ ghi nhận, không tính điểm, không nói ai viết. Số này chưa đo lại bằng cách đếm hiện tại.

**Lỗi gõ dấu kiểu Telex** (*"biến thế"* ← *"biến thể"*): chỉ ghi nhận để hỏi, không tính điểm, không nói ai viết.

**Chuẩn hoá Unicode NFC/NFD: ĐÃ BỊ BÁC BỎ.** Word tự chuẩn hoá NFC khi lưu. Xem `03-false-positive-guard.md` mục 6.
