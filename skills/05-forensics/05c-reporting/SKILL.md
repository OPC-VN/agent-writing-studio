---
name: 05c-reporting
description: Use when forensic evidence and scores must be turned into a Vietnamese review report with located issues, counterevidence, verification questions, and concrete fixes.
---

# Báo cáo kết quả giám định

## Tổng quan

Báo cáo phải giúp người đọc kiểm tra và sửa, không giúp người chấm kết tội nhanh hơn. Con số đứng
sau bằng chứng có vị trí, không đứng một mình.

## Thứ tự

Chế độ `audit`: mở đầu bằng mục “Đối chiếu bản tự khai”: số câu, số câu đã khai, ID không có hoặc trùng,
trích không khớp; số câu «chưa khai» và «chưa đối chiếu được» (kèm «sổ sửa có thể thiếu»), liệt kê từng câu
của cả hai loại; còn câu chưa đối chiếu thì không kết luận «khớp». ID không có hoặc trùng, hay trích không khớp, cũng không kết luận «khớp». Câu chưa khai: `co-writing`, `author-only`: bản tự khai coi câu đó do người viết,
liệt kê trung tính. `ai-drafting`: ghi «có thể khai thiếu, cần tác giả xác nhận» (hỏi để bổ sung bản tự khai, không phải vì điểm), không kết luận «khớp». Không ghi
`writing_mode`: xem `context.json`; vẫn không có thì ghi «chưa rõ cách viết, cần hỏi tác giả» (hỏi để bổ sung bản tự khai, không phải vì điểm), không kết luận «khớp».
Cả ba đều không suy ra máy viết. S/C mù ghi sau, nói rõ
không dùng để phán xét.

Mục này nêu từng lệnh `check_spans.py` đã chạy và mã thoát thật của nó; lệnh chưa chạy thì ghi là chưa chạy. Mã khác 0 mà không in bảng đối chiếu là lệnh hỏng, không phải bản khai lệch.

1. Phạm vi: tài liệu, ngôn ngữ, thể loại, phần không đọc được, trạng thái hiệu chỉnh.
2. Bảng S/C: điểm, khoảng vận hành, nhãn và cách đọc trung thực; với `insufficient_calibration`, ghi
   `S=null`, `C=null`, lý do và không tạo action band.
3. Findings theo mức độ rồi theo vị trí.
4. Dấu hiệu ngược lại, có lợi cho tác giả.
5. Bảng số chưa có nguồn để tự kiểm. Chỉ `priority_check`, `verified_fabrication` yêu cầu tác giả trưng nguồn.
6. Câu hỏi về findings mạnh nhất (chỉ `priority_check`, `verified_fabrication` gửi tác giả; mức khác để tự kiểm): tối đa 5 câu, 0 câu khi không có nhận xét đứng vững.
7. Giới hạn và hành động rẻ, đảo ngược được.

Dùng [mẫu báo cáo](../references/10-report-template-and-fixes.md).

## Một finding hoàn chỉnh

Mỗi finding theo mẫu ở mục 4 của mẫu báo cáo, đủ phản chứng, cách sửa và câu hỏi.

## Cách sửa

Tra bảng lỗi → cách khắc phục ở mục 3 của mẫu báo cáo. Không làm phẳng cả bài; không chèn câu chung chung cho đủ mục, chỉ bổ sung bằng chứng có thật.

Nếu người dùng chỉ yêu cầu review, không tự viết lại toàn văn.

## Ngôn ngữ

Báo cáo luôn bằng tiếng Việt. Với bài ngôn ngữ khác, giữ nguyên câu trích và thêm diễn giải tiếng
Việt; không dịch câu rồi dùng bản dịch làm bằng chứng ngôn ngữ.

## Ranh giới

Không viết “AI đã viết”. Viết “đoạn này mang các dấu hiệu…, nhưng cũng có thể do…; nên xác minh
bằng…”. `verified_fabrication` chỉ dùng sau khi con người kiểm nguồn.
