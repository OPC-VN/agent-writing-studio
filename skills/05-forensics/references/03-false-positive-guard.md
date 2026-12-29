# Chống báo oan — đọc TRƯỚC khi kết luận

Đây là file quan trọng nhất trong skill. Sai ở đây thì mọi thứ khác vô nghĩa, vì cái giá của một
kết luận sai không đối xứng: bỏ lọt một bài gian lận là mất công bằng; buộc tội oan một người
trung thực là huỷ hoại họ.

---

## 1. Con số phải nhớ

> **GPT-4 khi được prompt trực tiếp làm "chuyên gia giám định": nhận đúng 97–100% văn AI, nhưng gắn nhầm >95% văn NGƯỜI thành AI.**
> — *Fighting Fire with Fire: Can ChatGPT Detect AI-generated Text?*, arXiv 2308.01284, SIGKDD Explorations 2024

Và GPT-3.5 lệch **ngược lại**: phát hiện dưới 50% văn AI. Cùng một task, hai phiên bản model sai
theo hai hướng đối lập.

**Nghĩa là:** bản năng "đọc thấy giống AI" của chính bạn — agent đang đọc file này — **có thiên lệch
mạnh và đã được đo**. Bạn nghiêng về việc nói "AI". Hãy chủ động chống lại xu hướng đó bằng cách
bắt buộc viết `alternative_explanation` cho mọi nhận định.

Các thiên lệch khác đã có tài liệu:
- **Self-recognition bias** (arXiv 2404.13076, NeurIPS 2024): LLM nhận ra được văn của chính mình, và
  khả năng tự-nhận-ra càng cao thì self-preference bias càng mạnh. → **Không dùng model X để giám định
  văn nghi do chính họ hàng model X viết.** Nếu nghi bài do Claude viết, đừng để Claude là giám định
  viên duy nhất.
- **Overconfidence 20–60%** (arXiv 2505.02151): LLM đánh giá quá cao xác suất đúng của mình.
  → **Đừng tin `confidence` do chính bạn tự khai.**

---

## 2. Văn phong hành chính – học thuật tiếng Việt vốn dĩ là văn công thức

Đây là nguồn báo oan số một trong bối cảnh Việt Nam.

*"Đóng vai trò quan trọng"*, *"trong bối cảnh"*, *"tóm lại"*, *"đòi hỏi sự chung tay của toàn xã hội"*,
*"góp phần không nhỏ"* — đây là **văn phong chuẩn mực được dạy trong trường**, dùng trong mọi báo cáo,
tờ trình, sáng kiến kinh nghiệm ở Việt Nam **từ trước khi có ChatGPT**.

**Thực đo trong ca giám định 2026-08-29:**

| Văn bản | Cliché / 1000 âm tiết |
|---|---|
| Bài Tạp chí Cộng sản (người viết, Trưởng khoa Học viện Cán bộ) | **1,04** |
| Bài nghi vấn | **0,50** |

→ Bài của **người** có mật độ cliché **gấp đôi** bài nghi vấn. Nếu chấm bằng danh sách cliché viết tay,
hệ thống sẽ **kết tội bài của Tạp chí Cộng sản nặng hơn**.

**Kết luận vận hành:** mật độ cliché đo **THỂ LOẠI**, không đo nguồn gốc. Chỉ dùng nó sau khi đã
chuẩn hoá theo thể loại, và không bao giờ dùng một mình.

---

## 3. Người viết tiếng Anh không phải bản ngữ

Nếu bài là **tiếng Anh** do người Việt viết: Liang et al. (*Patterns*, arXiv 2304.02819) đo được
**7 detector thương mại phân loại nhầm 61,22% bài luận TOEFL của người viết không bản ngữ thành AI**,
trong khi gần 0% với học sinh bản ngữ Mỹ. Nguyên nhân: văn người học ngoại ngữ có perplexity thấp
do vốn từ hạn chế — **chính là tín hiệu bị coi là "AI"**.

→ Với bài tiếng Anh của học viên Việt Nam: **giảm mạnh trọng số mọi tín hiệu về "độ trơn tru ngôn ngữ"**,
và dựa nhiều hơn vào chuẩn mực thể loại + dẫn chứng.

---

## 4. Bẫy "control tồi" — bài học đắt nhất của skill này

Khi so bài nghi vấn với một bài mốc, **bài mốc phải thật sự tương đương**.

Trong một ca, bài mốc là một bài Tạp chí Cộng sản. Nó trích Mác–Lênin–Hồ Chí Minh–Văn kiện
**15 lần** — nghĩa là một phần lớn văn bản là **trích nguyên văn tài liệu chính thống**, thứ mà bất kỳ
mô hình ngôn ngữ nào cũng thấy **cực kỳ dễ đoán**. Perplexity thấp của bài mốc phần lớn phản ánh
*mật độ trích dẫn*, không phản ánh *do người viết*. Phép so đó không dùng được. Bài nghi vấn chưa rõ ai viết; ca này không cho biết cách đo nào đúng.

**Luật rút ra:**
- Bài mốc phải **loại bỏ hoặc chuẩn hoá phần trích dẫn nguyên văn** trước khi so sánh.
- Một bài mốc **không phải** phân bố. Không được nói "phân vị" khi chỉ có một bài.
- Mốc phải khớp: **thể loại · độ dài · trình độ tác giả · thời kỳ**.

**Khi bản đọc và một công cụ đo khác bất đồng mạnh:** không lấy trung bình, phải điều tra chỗ lệch (bài mốc, thể loại,
phần trích dẫn). Đọc và đo thống kê thấy những thứ khác nhau; cả hai đồng thuận cũng chưa chứng minh được nguồn gốc.
Script hay model đối chứng là tùy chọn và không thay được nguồn, bản nháp hoặc vấn đáp. Chỉ
trao đổi với tác giả, kiểm nguồn và xem bản nháp; không kết luận kỷ luật.

---

## 5. Diễn giải metadata cho đúng

Đọc `TotalTime` và `RSID` theo [forensics file](04-forensics-file.md). `TotalTime` **thấp KHÔNG phải bằng chứng gian
lận**; `RSID` **không phục dựng được thứ tự thời gian**.

### 5.1 Metadata của chính studio: hai chế độ `blind` và `audit`

Đoạn trên nói về metadata do phần mềm soạn thảo sinh ra. Còn một loại metadata khác, quan trọng
hơn nhiều khi bài đi qua chính repo này: **bản tự khai nguồn gốc** — `draft.meta.json` của trục 2 và
sidecar `polished.provenance.json` của trục 4. Đọc sai loại này cũng báo oan như đọc sai `TotalTime`,
chỉ khác là báo oan theo chiều ngược lại: **kết luận vô tội từ một phép đo không có thẩm quyền**.

Trục 5 vì thế chạy ở một trong hai chế độ, và phải nói rõ mình đang ở chế độ nào ngay trong báo cáo:

| Chế độ | Đầu vào | Dùng cho |
|---|---|---|
| `blind` (thiếu tệp đối chiếu, hoặc người dùng gõ `--blind`) | chỉ văn bản + `sentences.json` để neo finding; **không** nhận `draft.meta.json` | tài liệu từ ngoài, hiệu chuẩn, đối chứng độc lập |
| `audit` | thêm `draft.meta.json` và `draft.md`, đọc để đối chiếu **sau** khi bản đọc mù đã khoá; đối chiếu ID bằng `shared/scripts/check_spans.py` (0 gọi mô hình) | văn từ chính studio — trả **báo cáo liêm chính**, không trả điểm |

Thiếu `sentences.json` thì sinh lại **trước khi** chọn chế độ. Có bản tự khai mà vẫn chạy `blind` thì báo cáo ghi rõ «chưa đối chiếu bản tự khai» và lý do.
Xem [chỉ mục của đúng bản đọc](../../../shared/references/sentence-index.md).

Chỉ đối chiếu bản tự khai khi có đủ `draft.meta.json` và `draft.md`. Thiếu tệp nào thì bỏ phép đối
chiếu, ghi tên tệp thiếu vào `limitations[]` và chạy `blind`.

Bản tự khai thuộc `draft.md`. Ở `audit`, khi văn bản đọc là `polished.md` (index đã sinh lại từ nó), sau khi
khoá bản đọc mù chạy `python "<gốc_plugin>/shared/scripts/check_spans.py" --meta <ca>/draft.meta.json --text <ca>/draft.md --out <ca>/doi-chieu.json`, **không** kèm `--sentences`.
Nối câu của `polished.md` về **câu của `draft.md`**: trùng nguyên văn, hoặc qua `after` → `before`
trong `polish.diff.json`; không theo mã câu. Rồi tra câu đó trong kết quả `check_spans.py`: nằm trong danh sách
chưa khai thì ghi «chưa khai»; câu gộp có một phần chưa khai cũng ghi «chưa khai». Chỉ câu không nối được về
`draft.md` mới ghi «chưa đối chiếu được», **không** gọi là câu chưa khai hay câu máy viết, và ghi kèm
«sổ sửa có thể thiếu». Báo cáo nêu số câu và liệt kê từng câu của cả hai loại; còn câu chưa đối chiếu thì
không kết luận «khớp». Mã 0 không có nghĩa là không có câu chưa khai, phải đọc danh sách (`undeclared` trong
`doi-chieu.json`). Câu chưa khai: `co-writing`, `author-only`: bản tự khai coi câu đó do người viết,
liệt kê trung tính. `ai-drafting`: ghi «có thể khai thiếu, cần tác giả xác nhận», không kết luận «khớp». Không ghi
`writing_mode`: xem `context.json`; vẫn không có thì ghi «chưa rõ cách viết, cần hỏi tác giả», không kết luận «khớp».
Cả ba đều không suy ra máy viết.

**Luật đọc, không thương lượng:**

> Trên văn đã đi qua chính studio này, `low_signal` ở chế độ mù là **kết quả kỳ vọng, không phải bằng
> chứng**. Không lấy S/C mù của sản phẩm studio ra phán xét — dùng `audit`.

Lý do: trục 2 tránh đúng danh mục mà trục 5 dùng để soi, nên danh mục ấy không thấy được văn của studio. Điểm thấp ở đây không phải dấu hiệu tác giả cố lách.
Ở trạng thái 0 tell `calibrated`, trục 5 chỉ nhìn thấy **tell rẻ** (cụm đệm, kết lạc quan, bộ ba); những tật
đắt — cụ-thể-giả-định thay cho cụ-thể-đã-sống, khuôn đối xứng lặp cả bài — cần đọc trọn bài mới thấy. Số đo
của datum đầu tiên nằm ở `05d-calibration/references/01-corpus-log.md`.

Hệ quả cho người viết báo cáo:

- Ở `blind`, câu *"không tìm thấy dấu hiệu"* chỉ được phát biểu kèm phạm vi: **không tìm thấy dấu hiệu
  trong danh mục hiện có**, và danh mục đó chưa hiệu chuẩn. Không suy ra "bài do người viết".
- Ở `audit`, câu hỏi đổi hẳn: không phải *máy có đoán ra được không*, mà là **bản tự khai có khớp với
  văn bản không** — câu nào chưa khai (đọc theo `writing_mode`, không suy ra máy viết), ID nào trỏ trượt. Đó là câu hỏi trả lời được, và
  trả lời được bằng phép so tập hợp chứ không bằng phán đoán.
- Bản giao thiếu sidecar provenance là một **khiếm khuyết quy trình** đáng nêu trong báo cáo — nhưng
  vẫn **không** phải bằng chứng về nguồn gốc. Hai chuyện khác nhau, đừng gộp.
  Chỉ tính là khiếm khuyết khi chế độ giao đòi hồ sơ đi kèm (`full`). Với `document-only` và `author-original`, giao riêng
  Word và lưu hồ sơ trong ca là đúng quy trình. Ở mọi chế độ, thiếu hồ sơ đều không phải bằng chứng về nguồn gốc.
  Chưa rõ chế độ giao thì hỏi, không ghi là khiếm khuyết.

---

## 6. Tín hiệu đã bị BÁC BỎ bằng thực nghiệm — đừng dùng lại

| Tín hiệu | Vì sao bỏ |
|---|---|
| **Tỷ lệ NFC/NFD Unicode** | Word **tự chuẩn hoá NFC khi lưu**. Mọi file `.docx` đều thuần NFC. Vô dụng. |
| Ký tự ẩn (ZWSP, NBSP, narrow-NBSP, soft hyphen), em-dash, curly quotes | Đo trong ca thật: **0 lần** ở cả bài AI lẫn bài người. Tín hiệu tiếng Anh, không chuyển sang tiếng Việt. |
| MATTR-100 đơn độc | Thực đo: 0,851 / 0,823 / 0,865 cho bài nghi vấn / người / AI — **không phân biệt được**. |
| Danh sách cliché viết tay | Xem mục 2. |

---

## 7. Chính sách và pháp lý

**Thông tư 49/2026/TT-BGDĐT** (hiệu lực 15.08.2026) — lần đầu Việt Nam quy định về AI trong giáo dục
đại học. Nó yêu cầu **xác thực danh tính người học, lưu vết quá trình học tập, truy xuất và kiểm chứng**;
coi việc **không khai báo sử dụng AI khi được yêu cầu** là vi phạm liêm chính.
**Thông tư KHÔNG nêu tên và KHÔNG bắt buộc bất kỳ công cụ phát hiện AI nào.**

→ Luật Việt Nam thưởng cho **khai báo + lưu vết**, không chống lưng cho điểm số detector.

Quốc tế cùng hướng: Vanderbilt tắt Turnitin AI detector từ 16.08.2023 và giữ nguyên (phép tính của họ:
1% lỗi × 75.000 bài = **750 bài bị gắn cờ oan**). Chính Turnitin công bố FPR cấp câu ~**4%** và hướng dẫn
rằng câu được tô sáng là *"khu vực cần quan tâm"*, dùng để **mở đối thoại, không phải kết luận**.

---

## 8. Câu hỏi tự kiểm trước khi xuất báo cáo

1. Tôi đã hiệu chỉnh theo **thể loại** chưa?
2. Mỗi nhận định của tôi có **phản chứng** chưa?
3. Tôi có đang phạt tác giả vì **viết đúng văn phong được dạy** không?
4. Nếu bài này của **con tôi**, tôi có thấy báo cáo này công bằng không?
5. Bằng chứng mạnh nhất của tôi là **cứng** (nguồn không tồn tại) hay **xác suất** (văn nghe giống AI)?
6. Tôi đã nói rõ đây **không phải xác suất AI** chưa?
