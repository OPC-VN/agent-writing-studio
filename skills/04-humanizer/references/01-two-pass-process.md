# Quy trình hai lượt

Phương pháp trong file này thuộc bộ luật của studio; nguồn gốc tri thức ghi ở sổ xưởng (không nằm trong repo). Mọi ví dụ dưới đây tự soạn bằng tiếng Việt.

---

## 0. Trước khi sửa: điều kiện khởi động

Trục 4 **không chạy trên một văn bản không rõ nguồn gốc**. Phải có một trong hai:

- `draft.meta.json` do trục 2 sinh, có `machine_written_spans[]`; hoặc
- người dùng tự khai bằng lời: bài này tôi viết, bài này tôi nhờ mô hình viết rồi sửa, bài này của
  học viên và tôi được phép biên tập.

Ghi vào `source_declared.how` của `polish.diff.json` là `draft_meta` hay `user_declared`. Không có
khai báo thì dừng và hỏi — biên tập một bài không biết của ai là chỉnh sửa bài người khác.

Đọc thêm, theo đúng thứ tự: `§4` của hồ sơ thể loại (`shared/genres/<genre>.md`) → writer profile nếu
có → cột `fix` của những `tell_families` mà `§4` bật trong `shared/rules/vi-ai-tells.json`.

**Không mở điểm trục 5 của chính bài đang sửa.** Xem điểm rồi sửa cho điểm đẹp lên là tối ưu theo
thước đo, không phải biên tập. Trường `metadata.forensics_score_seen` phải là `false`.

---

## 0b. Nhận diện có hệ thống theo danh mục — TRƯỚC khi sửa chữ nào

Quy trình chuẩn của trục 4 có **bốn bước**, và bước một không phải là sửa:

1. **Nhận diện theo danh mục** — mục này.
2. **Sửa, giữ nguyên sự kiện** — mục 1.
3. **Tự kiểm hai câu hỏi** — mục 2.
4. **Chốt bản cuối** — mục 3, kèm cổng 0-token.

Bước 1 làm một lượt duy nhất, đi hết bài trước khi động vào câu nào. Cách làm:

- Duyệt **từng họ tín hiệu** mà `§4` của hồ sơ thể loại đã bật, theo đúng thứ tự trong
  `shared/rules/vi-ai-tells.json` — không duyệt theo cảm giác "đoạn này nghe lạ".
- Mỗi lượt bắt được ghi một dòng: `sentence_id` · tên họ · trích đúng cụm. Không ghi được
  `sentence_id` thì không được tính là một lượt.
- Đọc cột `vi_counterexample` và `genre_baseline` của họ đó **ngay lúc ghi**. Có phản chứng đúng với
  ngữ cảnh này thì gạch dòng vừa ghi, đừng để nó chờ tới lượt hai.
- Cuối bước 1, gộp các dòng theo đoạn để biết **đoạn nào dày tín hiệu nhất** — đó là thứ tự sửa ở
  lượt một, xem [bản đồ lỗi](04-error-fix-map.md) mục *Thứ tự sửa: cụm trước, lẻ sau*.

Vì sao phải nhận diện trọn trước: sửa tới đâu tìm tới đó thì mật độ tín hiệu của cả bài không bao giờ
hiện ra, và người sửa sẽ dồn công vào đoạn đầu chỉ vì đọc nó trước. Ngoài ra, một danh sách lập trọn
trước khi sửa là thứ duy nhất đối chiếu được với bản sau — sau khi văn đã đổi thì không ai dựng lại
được nó nữa.

Nhận diện trọn **không** có nghĩa là sửa từng dòng trong danh sách. Danh sách là bản đồ, không phải
danh sách việc; mục 1 vẫn viết lại theo nghĩa chứ không vá theo cờ.

---

## 1. Lượt một — viết lại theo nghĩa, không vá theo cờ

Lượt một **không giữ cấu trúc cố định**. Được gộp hai đoạn rời rạc thành một, tách một đoạn ôm ba ý
thành hai, đổi thứ tự câu trong đoạn, viết lại cả đoạn quanh ý chính của nó.

Đây là hàng rào chống Goodhart, không phải quyền tự do. Lý do: nếu chỉ được vá đúng những cụm bị đếm,
người sửa sẽ đi tìm cách làm cho counter tụt xuống thay vì làm cho đoạn văn nói đúng hơn. Vá từng cụm
sinh ra văn lai — câu đã hết cụm đệm nhưng vẫn không nói gì.

Cách làm trong một đoạn:

1. Đọc cả đoạn, viết ra **một câu** nói đoạn này để làm gì.
2. Nếu không viết nổi câu đó: đoạn rỗng. Đừng sửa câu chữ — báo lên như một finding nội dung, để tác
   giả bổ sung. Trục 4 không có quyền phát minh nội dung thay tác giả.
3. Viết nổi câu đó: sửa để đoạn phục vụ đúng câu đó, dùng các phép trong `moves_allowed` của `§4`.

Ví dụ (tự soạn):

> **Trước:** "Việc ứng dụng công nghệ số trong quản lý đóng vai trò quan trọng, góp phần nâng cao
> hiệu quả công tác điều hành của nhà trường trong bối cảnh hiện nay."
> **Câu-đoạn-để-làm-gì:** nói phần mềm mới rút ngắn thời gian duyệt đơn.
> **Sau:** "Từ tháng 3/2026, nhà trường duyệt đơn nghỉ học trên phần mềm thay vì trên giấy. Thời gian
> duyệt một đơn giảm từ hai ngày xuống nửa ngày."

Chú ý: bản sau **không thêm fact**. Con số "hai ngày xuống nửa ngày" chỉ được viết nếu tác giả đã nói
ở chỗ khác trong bài hoặc trong ngữ cảnh. Nếu tác giả chưa có số, bản sau dừng ở câu thứ nhất và phần
còn lại vào danh sách "chỗ cần tác giả bổ sung".

---

## 2. Hai câu hỏi kiểm — bắt buộc, không được bỏ

Sau lượt một, đọc lại bản mới và trả lời **thành văn** hai câu:

**Câu 1 — "Còn chỗ nào nghe như máy?"**
Không hỏi "còn tell nào chưa gạch". Hỏi: chỗ nào người đọc thật sẽ dừng lại vì câu văn không do ai cụ
thể nói ra? Thường là: câu không có chủ thể hành động, câu khen mà không kiểm được, câu chuyển đoạn
báo trước điều mục tiếp theo sẽ nói, câu kết hứa hẹn không có người chịu trách nhiệm.

**Câu 2 — "Tôi đã thêm hoặc bớt fact, tên, số, ngày, trích dẫn nào?"**
Trả lời bằng cách liệt kê, không bằng cách khẳng định "không có". Mọi thứ liệt kê được đưa vào
`facts_added[]` / `facts_removed[]`. Hai mảng này **phải rỗng**; có phần tử là fail-closed: dừng, trả
bản gốc, báo người dùng chỗ nào suýt bị thêm hoặc mất.

**Cách trả lời câu 2 sao cho không tự lừa mình:** liệt kê mọi **số, ngày, tên riêng, nguồn, và
mệnh đề khẳng định** có trong bản sau; với từng mục, chỉ ra nó nằm ở đâu trong bản trước (hoặc ở
đoạn khác của bài, ghi vị trí). Mục nào không chỉ được vị trí → đó là fact vừa thêm, dù câu "nghe
hợp lý". Khoảng trống mà tác giả cần điền không được lấp bằng câu chung chung: nó đi vào
`warnings[]` với tiền tố **"Chỗ cần tác giả bổ sung:"**, mỗi chỗ một dòng, nói rõ thiếu gì (ai làm,
mốc nào, việc gì). Bản sau dừng ở câu đã có căn cứ.

Câu 2 là lý do trục 4 an toàn hơn "viết lại cho hay". Người biên tập tự tin nhất vẫn hay đánh rơi một
mệnh đề điều kiện, và mệnh đề điều kiện là chỗ nghiên cứu sống hay chết.

---

## 3. Lượt hai — sửa nhỏ, không được mở lại cấu trúc

Lượt hai chỉ làm ba việc:

- Xử lý những chỗ câu 1 nêu tên.
- Thống nhất cách gọi một khái niệm trong toàn bài (chọn một tên, giữ nguyên).
- Kiểm lại `preserve[]` của `§4` — xem `02-protected-zones.md`.

Không gộp/tách đoạn ở lượt hai. Đổi cấu trúc hai lần liên tiếp là dấu hiệu người sửa đang mò, và
`polish.diff.json` sẽ không đọc được nữa.

Sau lượt hai, ghi `polish.diff.json` rồi chạy cổng ở bước 5 của `SKILL.md`. Cổng đó là script 0-token: nó đếm trước/sau và cảnh báo,
**nó không quyết định bản nào tốt hơn**. Cảnh báo CV độ dài câu tăng vọt nghĩa là bản sửa đang chèn
câu ngắn ngẫu nhiên cho "tự nhiên hơn" — đó là bơm burstiness giả, phải hoàn tác.

---

## 4. Bài mẫu thắng mọi luật

`voice_priority: [writer_profile, genre_default]` ở `§4` mọi thể loại không phải trang trí.

Khi có writer profile (`shared/writers/<slug>/`) hoặc người dùng đưa 1–3 bài cũ của chính họ: **bài
mẫu thắng**. Người viết hay mở câu bằng "Thật ra", hay dùng câu 40 âm tiết, hay lặp một cụm làm nhịp,
hay gọi "học sinh" chứ không gọi "người học" — giữ nguyên, kể cả khi một mục trong `vi-ai-tells.json`
nói ngược lại. Danh mục tell là mặc định khi chưa biết gì về người viết; biết rồi thì nó nhường.

Không có profile mà cũng không có bài mẫu: giữ những đặc điểm lặp lại **trong chính bản thảo** — đó
là bằng chứng gần nhất về giọng của tác giả.

Chưa có profile nhưng người dùng đưa được **1–2 bài mẫu ngay trong lượt**: vẫn dùng, ở mức hồ sơ
`status: draft` — chỉ gợi ý về giọng, không ép `fingerprint`, và `polish.diff.json` khai
`profile_used: "ad-hoc (n bài, chưa xác nhận chính chủ)"`. Ba ràng buộc đầy đủ ở
[chế độ đầu ra](06-output-modes.md) mục 4.

---

## 5. Ba chế độ trả kết quả

| Chế độ | Trả gì | Dùng khi |
|---|---|---|
| **Dán-text** | Danh sách tín hiệu theo `sentence_id` → bản đã sửa → `polish.diff.json` | Người dùng dán văn bản thẳng vào lượt |
| **File** | Chỉ ghi bản cuối vào file đích; sổ ghi để cạnh, không chèn vào trong | Người dùng đưa đường dẫn |
| **Nhúng-trong-task** | Chỉ bản cuối, không một câu diễn giải nào | Trục 4 là một bước của quy trình lớn hơn |

Hợp đồng đầy đủ của từng chế độ — cái gì được in, cái gì tuyệt đối không được đụng — ở
[chế độ đầu ra](06-output-modes.md). Cả ba chế độ đều **bắt buộc** sinh `polish.diff.json` với
`metadata.stylometric_polish: true`; chế độ nhúng ghi nó ra ngoài phần văn bản chứ không bỏ.
