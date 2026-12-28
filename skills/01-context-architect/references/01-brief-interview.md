# Phỏng vấn bối cảnh

Nguồn phương pháp: bộ luật của studio; sổ xưởng (ngoài repo).

Câu hỏi **không do skill nghĩ ra**. Skill đọc `intent_questions[]` ở `§1` của hồ sơ thể loại và hỏi đúng
từng câu ở đó.

## Luật số một: không viết gì trước khi đủ

`stop_if_missing[]` ở `§1` là **điều kiện dừng, không phải lời khuyên**. Còn một mục chưa gỡ được thì
trục 1 dừng, ghi mục đó vào `intent.unresolved[]` của `context.json`, và trục 2 từ chối viết. Thiếu
chính lõi một câu thì để `thesis_one_sentence` rỗng và ghi lý do vào `unresolved[]`.

Mục chưa hỏi thì hỏi. Nếu người dùng đã trả lời «chưa có thông tin», không hỏi lại. Nêu dữ kiện
cần cung cấp và chờ thông tin mới. Nếu dữ kiện đó thuộc `stop_if_missing[]`, vẫn dừng.

Ba cách lách hay gặp, cả ba đều cấm:

- **Tự trả lời hộ.** Suy ra một đáp án hợp lý rồi coi như đã hỏi. Nếu buộc phải suy, mục
  `answers[].source` phải ghi `inferred`, và người dùng phải xác nhận trước khi trục 2 chạy.
- **Viết thử một đoạn "cho dễ hình dung".** Một đoạn viết ra sẽ neo cả bài vào giả định chưa kiểm.
- **Đổi câu hỏi khó thành câu hỏi dễ.** "Kết quả nào sẽ bác bỏ giả thuyết?" không được thay bằng
  "Anh kỳ vọng kết quả thế nào?".

## Bốn lượt hỏi

**Lượt 1 — lấy nguyên văn.** Đề bài, yêu cầu, hạn nộp, giới hạn từ: chép đúng lời người dùng vào
`intent.task`, không diễn giải. Diễn giải sớm là chỗ mất yêu cầu đầu tiên.

**Lượt 2 — hỏi theo `intent_questions[]`.** Hồ sơ chỉ có `§5`: dùng `§1` của hồ sơ mà
`write_with` của nó chỉ, ghi vào `constraints[]`. Mỗi câu một mục trong `intent.answers[]`. Câu nào lời giao
hoặc tài liệu đã trả lời thì ghi luôn, `source` là `user` hoặc `document`, không hỏi lại. Còn lại hỏi **từng
câu**, không gộp năm câu vào một tin nhắn: người trả lời gộp sẽ bỏ qua câu khó nhất. Cụ thể, mỗi tin chỉ hỏi một phần tử của `intent_questions[]`,
giữ đủ các vế trong phần tử đó. Văn bản hành chính hỏi riêng chức vụ và họ tên người ký, nơi nhận và
dòng lưu, số và ký hiệu, tên cơ quan và cơ quan chủ quản. Khi `§1` khai
cách hỏi theo góc nhìn — `research.md` dùng lối này — thì hỏi lần lượt từ từng góc, vì
người phản biện phương pháp và người dùng kết quả không hỏi cùng một câu. Câu trả lời ghi **kết
luận** của người dùng (≤ 600 ký tự); người dùng dán cả tài liệu vào thì tài liệu ấy thành một con trỏ
trong `brain_pointers[]`, không nằm trong `answer` — xem [cầu kho tri thức](03-knowledge-bridge.md) mục "Ba lỗ rò".

### Nguồn và trạng thái từng câu trả lời

- Chỉ ghi `source: user` khi người dùng đã nói đúng nội dung đó hoặc xác nhận riêng dòng đó.
  Im lặng hoặc không sửa một dòng chưa phải xác nhận. Tách lời họ khỏi phần mình suy.
- Nếu người dùng bác một dòng mà chưa cho nội dung thay, bỏ dòng đó và hỏi lại một lần.
  Ghi câu thay thế sau khi nhận được lời đáp. Áp cả với ràng buộc như chuẩn trích dẫn và số từ.
- Giữ riêng các trạng thái. Khi người dùng nói «chưa có thông tin», ghi đúng lời họ.
  Khi chưa nhận được câu trả lời, ghi «chưa được cung cấp» và bỏ khóa `source`.
  Chỉ ghi «xác nhận là không có» khi có lời xác nhận. Số hoặc ngày «chưa được cấp» cũng
  cần căn cứ riêng. Khi đã ghi «chưa có thông tin» cho đúng dữ kiện, chờ thông tin mới từ
  người dùng. Ghi vào `intent.unresolved[]` chỉ khi điều thiếu nằm trong `stop_if_missing[]`.
- Tên mô tả trong lời giao chưa đủ căn cứ điền tên chính thức vào ô khung. Hỏi tên cần in nếu ô
  bắt buộc chưa được hỏi và chưa có lời đáp trực tiếp. Giữ nguyên tên cơ quan người dùng đã đưa,
  không tự rút gọn. Muốn dùng tên ngắn thì hỏi trước.
- Mục không áp dụng theo luật của thể loại ghi `source: document`. Dẫn tới mục luật làm căn cứ.

**Lượt 3 — lõi một câu.** Viết `intent.thesis_one_sentence`. Phép thử **do `§1` của hồ sơ thể loại
khai, không do skill đặt ra** — hỏi sai phép thử là ép bài vào khuôn của một thể loại khác:

- **Thể loại lập luận** (`essay`, `research`): một câu **có thể bị phản bác**. Nói được
  câu ngược lại mà vẫn là một phát biểu nghiêm túc thì đạt. "Bài này bàn về AI trong giáo dục" không
  đạt — câu ngược lại vô nghĩa.
- **Truyện** (`novel.md` `§1`): một câu gồm **nhân vật chính muốn gì – cái gì cản – mất gì nếu thua**.
  Câu ấy không phản bác được, và không cần phản bác được: tiểu thuyết thuyết phục bằng thứ người đọc
  tin là đã xảy ra, không bằng lập luận. Đòi nó "phản bác được" là đòi sai thể loại.
- **Còn lại:** lấy đúng phép thử mà `intent_questions[]` và `stop_if_missing[]` của hồ sơ khai —
  `blog.md` hỏi sau khi đọc người ta **mang về được gì**, `journalism.md` hỏi **ai làm gì, ở đâu,
  khi nào**.

Đưa câu ấy lại cho người dùng xác nhận; đây là lúc rẻ nhất để phát hiện hai bên đang nói về hai bài
khác nhau.

**Lượt 4 — ràng buộc.** `constraints[]`: số từ, chuẩn trích dẫn, điều cấm nói, định dạng nộp. Đánh
dấu `hard: true` cho thứ mà vi phạm là hỏng bài chứ không phải trừ điểm.

## Chân dung độc giả

Khoá bắt buộc gồm hai nhóm: `audience_fields[]` ở `§1` của thể loại, và các khoá `required` trong
`shared/writers/audience.schema.json` trừ `id` (`expertise_level`, `already_knows`, `does_not_know`,
`pains`, `expectations`, `drop_off_triggers`, `reading_channel`) mà reader testing đọc theo đúng tên.
Hình dạng và ý nghĩa từng khoá ở chính file đó. Hỏi tối thiểu: trình độ, đã biết gì, chưa biết gì,
nỗi đau, kỳ vọng, thứ khiến họ bỏ đọc, kênh đọc.

`audience.unconfirmed_fields` liệt kê tên khóa còn thiếu hoặc chưa có căn cứ. Hồ sơ mới ghi `[]`
khi không còn khóa nào như vậy. Không dùng `null` cho khóa bắt buộc. Khi người dùng chưa biết,
ghi chuỗi «chưa có thông tin», với mảng thì ghi `["chưa có thông tin"]`. Riêng `expertise_level`
ghi `unknown`. Giữ tên khóa trong danh sách, chỉ bỏ tên khi có căn cứ mới.

Hỏi mỗi khóa một lần ở trục 1 hoặc trục 2. Phần tự suy phải được hỏi trước khi trình dàn ý.
Nếu bị bác thì bỏ suy luận và hỏi lại một lần. Người dùng không có câu thay thì ghi theo cách
«chưa có thông tin» ở trên. Đã ghi cách này thì không hỏi lại, trừ khi người dùng đưa thông tin mới.
Chỉ dừng vì thiếu dữ kiện nằm trong `stop_if_missing[]`. Thiếu các khóa độc giả khác vẫn trình
dàn ý, kèm một dòng nêu khóa chưa biết. Điều chưa từng được trả lời vẫn là chưa được cung cấp.

Chỉ dùng `source` chung khi cùng một nguồn áp cho cả chân dung. Với hồ sơ cũ thiếu danh sách,
đối chiếu từng trường với lời người dùng hoặc tài liệu gốc. `source: user` hay `source: interview`
chung chưa đủ làm căn cứ cho từng trường.

### Dùng chân dung

Bỏ qua mọi khóa trong `unconfirmed_fields` trước khi dùng chân dung. Ghi tên các khóa bị bỏ qua
vào giới hạn của lượt. Với hồ sơ cũ, cũng bỏ qua giá trị `null` và trường chưa có căn cứ.
Chỉ dùng phần đã có căn cứ cho quyết định về người đọc.

Hai nhầm lẫn phải tránh:

- **Độc giả không phải người chấm.** Bài nộp hội đồng có hai đối tượng khác nhau, và `expectations`
  của họ khác nhau. Khai cả hai thì tách thành hai chân dung, đừng trộn.
- **Chân dung không loại trừ ai thì chưa phải chân dung.** Điền `not_this_audience`.

## Persona người viết

`writer_profile_ref` trỏ tới hồ sơ giọng theo thứ tự ở [cầu kho tri thức](03-knowledge-bridge.md): kho tri thức →
station → repo, **không nhúng nội dung**. Không có
hồ sơ thì để `null` và viết theo giọng mặc định của thể loại — không bịa ra một giọng. Hồ sơ
`status: draft` (dưới 3 bài) chỉ dùng để tham khảo. Cách dựng hồ sơ ở
[hiệu chỉnh giọng](04-voice-calibration.md).

## Kết thúc phỏng vấn

`context.json` hợp lệ theo `shared/schemas/context.schema.json`, và:

- `answers[]` phủ hết `intent_questions[]` của `§1`;
- `unresolved[]` rỗng, hoặc nếu không rỗng thì đã nói thẳng với người dùng rằng bài chưa viết được;
- mọi `answers[].source: inferred` đã được xác nhận;
- không nguyên văn tài liệu riêng tư nào lọt vào file — kho tri thức chỉ vào bằng con trỏ, xem
  [cầu kho tri thức](03-knowledge-bridge.md).
