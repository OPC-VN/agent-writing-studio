# Chính tả — phụ thuộc tuỳ chọn, không phải thành phần của repo

## 1. Quyết định cấp phép: KHÔNG vendor

Repo **không có bộ kiểm chính tả**. Từ điển hunspell tiếng Việt đã kiểm mang điều khoản **GPLv2**, đưa vào sẽ
kéo nghĩa vụ cấp phép sang cả repo. Vì vậy không vendor một dòng nào, không rút danh sách từ, không sinh
file dẫn xuất từ nó.

---

## 2. Người dùng tự cài (tuỳ chọn)

Muốn kiểm chính tả thì người dùng tự cài trên máy mình: gói tiếng Việt của Word, LibreOffice, Google Docs,
hoặc `hunspell -d vi_VN -l <file>` để in danh sách từ lạ.

Trục 4 **không tự cài gì**, không tải từ điển về, và không nhắc lại đề nghị này nếu người dùng đã từ
chối một lần.

---

## 3. Hai chuẩn đặt dấu — không được coi là lỗi

Từ điển tiếng Việt thường có hai biến thể: **kiểu cũ** (`hòa`, `thủy`, `úy`) và **kiểu mới** (`hoà`,
`thuỷ`, `uý`). Cả hai đều đúng chính tả; khác nhau ở quy ước đặt dấu thanh, không ở đúng sai.

Bài máy viết mới mặc định dùng «hòa, ủy». Bài có sẵn giữ kiểu của tác giả.
Xem [hướng dẫn chọn chuẩn](../../../shared/references/vi-text-format.md) cho dấu, khoảng trắng, số và ngày.

Luật cho trục 4:

- **Không đổi kiểu đặt dấu của tác giả.** Đây là thói quen gõ, thuộc "chi tiết người phải giữ"
  (`03-anti-overcorrection.md` mục 3).
- **Trộn hai kiểu trong một bài** là điều đáng nói với tác giả, nhưng chỉ ở mức hỏi. `counters.py`
  xuất `unicode.tone_style` với ba trường `old` / `new` / `mixed`; con số đó là mô tả, không phải
  lệnh sửa. Bài ghép từ nhiều nguồn hợp pháp cũng trộn.
- **Chọn kiểu nào khi tác giả nhờ thống nhất:** hỏi tác giả, không tự quyết. Nếu writer profile có
  trường `tone_style` thì theo profile.

---

## 4. Lỗi chính tả nói về ai

Lỗi chính tả nói về **người gõ**, không nói về máy. Một bài nhiều hay ít lỗi gõ
đều không cho biết ai viết. Trục 4 không được dùng mật độ lỗi chính tả làm tín hiệu nguồn
gốc, và trục 5 cũng không.

Khi sửa lỗi chính tả, ba chỗ vẫn thuộc vùng bảo vệ:

- **Trích dẫn nguyên văn** — kể cả lỗi nằm trong trích dẫn. Sai thì ghi `[sic]`, đừng sửa.
- **Tên riêng** — người, tổ chức, địa danh, tên sản phẩm. Hỏi, đừng đoán.
- **`known_typos[]` của writer profile**, nếu có. Sửa được, nhưng phải liệt kê ra cho tác giả, không
  sửa lặng lẽ.
