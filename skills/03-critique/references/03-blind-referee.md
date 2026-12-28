# Chấm mù — quy trình bốn bước

Nguồn phương pháp: bộ luật của studio; sổ xưởng (ngoài repo).

Luật gốc: **người chấm không được nhận câu hỏi
mớm, và không được biết phần nào do máy viết, trước khi chấm xong.** Đây là luật quan trọng nhất của
trục 3; hồ sơ thể loại bật nó bằng `blind_referee: true` ở §3.

## Vì sao

Ba cơ chế, cơ chế nào cũng đủ để làm hỏng một lượt chấm:

1. **Neo bởi câu hỏi mớm.** "Anh xem giúp đoạn 3 có yếu không" biến việc chấm thành việc đi tìm bằng
   chứng cho một kết luận đã có. Sau câu đó, đoạn 3 sẽ yếu — kể cả khi nó không yếu.
2. **Neo bởi nguồn gốc.** Biết trước đoạn nào do máy viết thì điểm sẽ chấm cho *nguồn gốc* chứ không
   cho *chất lượng*. Nguy hiểm gấp đôi ở repo này, vì trục 2 tự khai `machine_written_spans[]` — bản
   tự khai trung thực sẽ trở thành hình phạt, và lần sau sẽ không ai khai nữa.
3. **Thiên vị bản thân.** Khi bài do chính mô hình này viết ở trục 2, việc đọc `draft.meta.json`
   trước làm hỏng nốt lớp bảo vệ cuối. Xem `skills/05-forensics/references/03-false-positive-guard.md` mục 1
   về self-recognition bias.

## Bốn bước, đúng thứ tự

### Bước 1 — Đọc trôi

Trước khi đọc bài, lấy thể loại, đề bài, barem và tư liệu nguồn từ lời người dùng; thiếu thì hỏi một lượt, nói rõ là
không tự lấy từ `context.json`. Người dùng nói không có barem thì dùng §3.

Đọc hết một mạch. **Chưa chấm, chưa ghi finding.** Ghi đúng ba dòng:

- bài này nói gì, viết lại thành một câu;
- chỗ nào phải đọc lại lần hai mới hiểu;
- câu hỏi đầu tiên muốn hỏi tác giả.

Được xem: bản thảo, đề bài hoặc barem thật (`rubric_source`), §3 của hồ sơ thể loại, và tư liệu nguồn mà
người dùng đưa thẳng cho lượt chấm.
Cấm xem: `context.json`, `draft.meta.json`, lịch sử hội thoại của trục 2, mọi lời dặn kiểu "chú ý đoạn X".
Thiếu chân dung độc giả hoặc tư liệu thì **không** mở phong bì sớm: `retention` dùng độc giả mặc định của thể
loại, rà dẫn nguồn không suy đoán; cả hai ghi vào `limitations[]`.

Chọn đúng một bản để chấm. Trước khi khóa điểm, chỉ mở bản đó và chỉ mục sinh từ chính bản đó.
Không mở bản nháp trước, chỉ mục câu của bản khác hoặc phiếu cũ. Theo
[cách lấy chỉ mục của đúng bản](../../../shared/references/sentence-index.md).

### Bước 2 — Chấm từng tiêu chí

Với **mỗi** `criteria[]` mà §3 khai: trưng ra thứ trường `evidence` đòi, trả lời câu hỏi ở trường
`question`, rồi mới cho điểm. Đúng thứ tự đó — cho điểm trước rồi đi tìm lý do là cách nhanh nhất để
biến ấn tượng thành điểm số.

Chấm **riêng** từng tiêu chí. `critique.schema.json` cố ý không có điểm tổng: cộng gộp che mất
chuyện văn trơn tru đang gánh cho lập luận yếu, đúng thứ repo này tồn tại để không làm.

Tiêu chí của hồ sơ dùng thay không áp được cho thể loại này (đề cương chưa có kết quả) thì không đưa
vào `criteria_scores[]`: không cho 0, không tự suy ra điểm; ghi tên tiêu chí và lý do vào `limitations[]`.

### Bước 3 — Chạy lăng kính

Chạy đúng các `lenses[]` mà §3 bật, không hơn không kém, theo
[`01-lenses.md`](01-lenses.md). Mỗi finding phải có vị trí, câu trích, bằng chứng, **phản
chứng** và câu hỏi xác minh. Rà dẫn nguồn ([`06-source-check.md`](06-source-check.md)) bắt buộc, không phụ
thuộc `lenses[]`, chạy xong ở bước này, trước khi mở phong bì.

Vị trí neo bằng `sentence_id` của `sentences.json` **do studio sinh** (`extract.py`), **không tự đếm
câu**. Không có `sentences.json` thì xin sinh trước khi chấm. Sinh rồi mà văn bản còn sửa thì sinh lại.
Chỉ đối chiếu bản tự khai khi có đủ `draft.meta.json` và `draft.md`. Thiếu tệp nào thì bỏ phép đối
chiếu và ghi tên tệp thiếu vào `limitations[]`. Nếu đủ, **sau khi khoá phần chấm** mới chạy
`python "<gốc_plugin>/shared/scripts/check_spans.py" --meta <ca>/draft.meta.json --text <ca>/draft.md`
để biết id nào đã dịch. Đó là phép đối chiếu bản tự khai với bản nháp của nó sau khi khóa điểm,
không phải cách lấy chỉ mục cho bản cuối. Lăng kính chạy thừa hoặc không chạy được đều ghi vào `limitations[]`.

Điểm ở bước 2 được phép hạ nếu lăng kính tìm ra thứ chưa thấy — nhưng phải ghi rõ finding nào làm
đổi điểm nào.

### Bước 4 — Mở phong bì, rồi viết `must_fix`

Chỉ đến đây mới được đọc `draft.meta.json`, `context.json` và mọi lời dặn đã tạm gác.

Được dùng cho: **xếp thứ tự ưu tiên** `must_fix[]`, và ghi thêm vào `limitations[]` thứ mình đã không
thấy được.

**Không** được dùng để: đổi điểm ở bước 2, thêm finding mới, hoặc rút finding đã có. Bằng chứng
không đổi vì biết ai viết ra nó.

## Niêm phong

Chỉ ghi `blind_referee: true` vào `critique.json` khi cả bốn bước đã chạy đúng thứ tự. Nếu người dùng
đã kịp mớm câu hỏi, hoặc `draft.meta.json` hay `context.json` đã nằm sẵn trong ngữ cảnh trước bước 1, thì:

- vẫn chấm bình thường;
- ghi `blind_referee: false`;
- ghi vào `limitations[]` đúng thứ đã nhìn thấy trước.

Khai `true` khi thực tế không mù là hỏng thứ duy nhất mà trường đó dùng để bảo đảm.

## Khi hồ sơ thể loại khai `blind_referee: false`

Có thể loại mà bối cảnh là một phần của tiêu chí — bản thảo tiếp theo của một loạt bài, hay bài viết
cho một khách hàng có hồ sơ giọng riêng. Khi §3 khai `false`, được đọc bối cảnh từ đầu, nhưng ba
điều vẫn giữ nguyên: chấm từng tiêu chí riêng, mỗi finding có phản chứng, và câu hỏi mớm vẫn bị gác
đến bước 4.
