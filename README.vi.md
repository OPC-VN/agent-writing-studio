# agent-writing-studio

**Từ 0.7.0** có thể giữ nguyên văn, cùng viết hoặc soạn theo định hướng. [Kiểm tra bản giao](GUIDE.vi.md#kiểm-tra-bản-giao) mô tả cách gắn phản biện với đúng phiên bản, giữ công bố và chỉ giao Word khi được phép. Các ví dụ cũ về hồ sơ đi kèm áp dụng cho chế độ mặc định.

![agent-writing-studio](docs/media/banner.svg)

[English](README.md) · **Tiếng Việt**

**Một xưởng viết bằng AI agent cho chữ tiếng Việt: từ lúc chưa có chữ nào đến lúc nghiệm thu bản giao.**

**Dùng để làm gì:** viết bài tiếng Việt vẫn ra giọng của chính bạn — agent hỏi cho rõ rồi mới viết,
chấm bản nháp theo barem, biên tập về giọng bạn mà không đụng dữ kiện, và tự khai câu nào do máy viết.

**Cho ai:** sinh viên và giảng viên, người viết và biên tập viên, đội nội dung — truyền thông viết bằng
tiếng Việt và làm việc với một AI agent (Claude Code, Codex hoặc Antigravity).

**Ba ví dụ bạn có thể nhờ:**

1. *«Giúp tôi viết bài nghị luận 1.200 chữ về AI trong trường học.»* → hỏi đề bài, dàn ý chờ bạn
   duyệt, bản nháp, rồi phản biện từng tiêu chí.
2. *«Sửa bài blog này cho giống giọng tôi, không đổi dữ kiện nào.»* → sửa về giọng bạn, mỗi nhát sửa
   có lý do; dữ kiện và độ mạnh nhận định giữ nguyên.
3. *«Xem báo cáo này có đoạn nào giống máy viết không.»* → báo cáo giám định: từng đoạn đáng ngờ, một
   cách giải thích khác và câu hỏi để kiểm — không bao giờ kết tội.

[**Cài đặt**](GUIDE.vi.md#cài-đặt) · [**Cách dùng**](GUIDE.vi.md#bài-đầu-tiên-mười-phút) ·
[**Trang web**](https://opc-vn.github.io/agent-writing-studio/) · [Hệ sinh thái OpcOS](ECOSYSTEM.md)

Repo này không phải một ứng dụng, không có nút bấm và không chạy trên máy chủ nào. Nó là **một bộ
hướng dẫn cho AI agent** (Claude Code, Codex, Antigravity) — dạng thư mục chứa file văn bản mà agent
đọc rồi làm theo. Bạn cài nó như một plugin của agent (hoặc mở thẳng thư mục repo), sau đó nói chuyện
với agent bằng tiếng Việt bình thường.

> **Thuật ngữ ngay từ đầu.** *Agent* = trợ lý AI có thể đọc file trên máy bạn và chạy lệnh, không chỉ
> chat. *Skill* (kỹ năng) = một thư mục có file `SKILL.md` mô tả cho agent biết **khi nào** dùng và
> **làm theo trình tự nào**; agent tự nạp khi gặp đúng tình huống. Toàn bộ repo này là 9 skill (5 trục
> ở `skills/`, trong đó trục 5 chứa 4 skill con) cộng với dữ liệu dùng chung và 7 lệnh chạy lẻ.

Mới dùng lần đầu? Đọc [`GUIDE.vi.md`](GUIDE.vi.md) — một ca đi trọn năm trục, từng bước.

## Bắt đầu trong hệ OpcOS

- **Khi cài tích hợp trong OpcOS:** Đọc và tuân thủ quy tắc OpcOS; thư mục trạm phân giải tự động qua `python scripts/station_resolve.py root` và `workspace.station.json`, tách hẳn dữ liệu khỏi mã nguồn.
- **Khi cài riêng lẻ (không có OpcOS):** Bỏ qua phần OpcOS, chỉ đọc và làm theo [GUIDE.vi.md](GUIDE.vi.md) cùng cấu trúc trạm độc lập của chính repo này.

[Hướng dẫn chi tiết](GUIDE.vi.md) · [Vai trò hệ sinh thái](ECOSYSTEM.md) · [Tìm hiểu OpcOS](https://opc-os.one/)

---

## 1. Repo này làm gì (đọc trong 5 phút)

Viết một bài tử tế có năm việc, và bốn trong năm việc đó **không phải là gõ chữ**:

| Giai đoạn | Tên trong repo | Việc thật sự làm |
|---|---|---|
| **1. Bối cảnh** | `01-context-architect` | Hỏi cho ra đề bài, luận đề, ai đọc, ai chấm, bằng chứng đang có trong tay. Chưa gỡ hết thì **dừng, không viết**. |
| **2. Viết nháp** | `02-cowriter` | Dựng dàn ý theo số tầng của thể loại, **chờ bạn duyệt**, rồi mới viết văn xuôi — kèm bản tự khai câu nào do máy viết. |
| **3. Phản biện** | `03-critique` | Chấm từng tiêu chí riêng theo barem của thể loại, soi ngụy biện và chỗ khẳng định không có gì đỡ. **Không có điểm tổng** — điểm tổng che mất chỗ yếu. |
| **4. Biên tập** | `04-humanizer` | Sửa văn về phía giọng của chính tác giả. Cấm thêm hay bớt số liệu, cấm đổi mức mạnh của khẳng định. |
| **5. Giám định** | `05-forensics` | Đọc bài, chỉ ra chỗ có dấu hiệu do AI viết, kèm phản chứng và câu hỏi để xác minh. |

Năm việc đó là **trục Y** (năm giai đoạn, chạy tuần tự). Nhưng một bài luận thi và một chương tiểu
thuyết không chấm giống nhau, không cấm giống nhau. Phần "khác nhau theo thể loại" nằm ở **trục X**:
mỗi thể loại là **một file dữ liệu**, không phải một skill riêng.

### Ai dùng, dùng khi nào

- **Giảng viên, biên tập viên** — cần một bản phản biện có vị trí, câu trích và câu hỏi để hỏi lại
  tác giả (giai đoạn 3), hoặc cần nhìn xem bài nộp có dấu hiệu máy viết không (giai đoạn 5).
- **Người viết** (nghiên cứu, chính luận, blog, tiểu thuyết) — cần một người đối thoại ép mình nói rõ
  luận đề trước khi viết (giai đoạn 1–2), và một biên tập viên không làm mất giọng mình (giai đoạn 4).
- **Người quản lý chương trình đào tạo** — cần một quy trình có **vết làm việc**, để nói được bài này
  đã đi qua những bước nào và ai (hay cái gì) viết phần nào.

**Không dùng repo này để** kết tội ai đó gian lận (xem mục 5), hay để "né máy chấm AI" — mục 5 giải
thích vì sao đó là ranh giới cứng chứ không phải lời khuyên.

---

## 2. Ma trận 5 trục × 10 hồ sơ thể loại — và trạng thái thật

Tài liệu tầm nhìn gốc của chủ repo ([`docs/VISION.md`](docs/VISION.md)) mô tả một ma trận **5 giai đoạn ×
5 loại hình = 25 giao điểm**. Bản triển khai giữ nguyên ma trận đó nhưng **không đẻ ra 25 skill**.

### Vì sao là "5 skill × dữ liệu thể loại", không phải 25 skill

Cách *chấm* một bài luận và một bài blog khác nhau ở **tiêu chí**, không khác ở **quy trình chấm**.
Nếu tách thành 25 skill thì:

- có 25 chỗ để lệch nhau: kỳ vọng thể loại của người chấm (giai đoạn 3) và của người giám định
  (giai đoạn 5) sẽ trôi mỗi nơi một kiểu;
- agent phải chọn giữa 25 mô tả cạnh tranh nhau, và sẽ chọn sai;
- thêm một thể loại mới nghĩa là viết thêm 5 skill.

Vậy nên: **thể loại là dữ liệu, skill là logic.** Mỗi thể loại là **một file Markdown** trong
`shared/genres/`; hồ sơ đầy đủ có đúng năm mục đánh số — mục §1 cho giai đoạn 1, §2 cho giai đoạn 2, và cứ thế.
Giao điểm (giai đoạn *i*, thể loại *j*) = skill *i* đọc mục §*i* của file thể loại *j*. Thêm thể loại
mới = thêm **một file**, không sửa dòng code nào. Không skill nào được phép viết `if genre == "novel"`.

### Trạng thái từng trục

*(lấy từ nhật ký cổng nội bộ của đợt xây)*

| Trục | Skill | Trạng thái | Đã chạy thật trên ca nào |
|---|---|---|---|
| Y1 | `01-context-architect` | ✅ có `SKILL.md` + 4 tài liệu tham chiếu | ca `ca-mau-01` — đề bài về AI trong bài tập về nhà |
| Y2 | `02-cowriter` | ✅ | cùng ca trên: bài 994 từ, tự khai 100% máy viết |
| Y3 | `03-critique` | ✅ | bài hội thảo thật 6.307 chữ, và ca `ca-mau-01` |
| Y4 | `04-humanizer` | ✅ | ca `ca-mau-01`: 9 nhát sửa trên 8 câu |
| Y5 | `05-forensics` | ✅ router + 4 skill con | ca hội thảo; ca `ca-mau-01` chấm mù bởi model khác |
| Y5a | `05-forensics/05a-reading` | ✅ | đọc mù, gán nhãn từng câu, mỗi nhận định kèm phản chứng |
| Y5b | `05-forensics/05b-scoring` | ✅ | tính hai con số S và C sau khi bản đọc đã khoá |
| Y5c | `05-forensics/05c-reporting` | ✅ | báo cáo tiếng Việt: vị trí, cách sửa, câu hỏi xác minh |
| Y5d | `05-forensics/05d-calibration` | ✅ | quản lý bộ bài mẫu, đo báo oan, hiệu chuẩn ngưỡng |

Bốn skill con của trục 5 nằm **bên trong** `skills/05-forensics/` (từ v0.1.1), nên `ls skills/` ra
đúng **năm thư mục — một thư mục một trục**. Mọi đường vào trục 5 vẫn qua router; router trỏ skill con
bằng đường tương đối, không phụ thuộc việc agent có tự dò skill lồng nhau hay không.

Chín skill, **không có** router tổng — router chỉ nên xây khi năm trục đã ổn định, và hiện chưa tới lúc.

### Mười hồ sơ thể loại

`full` = có đủ năm mục, dùng được cho cả năm trục. `partial` = **chỉ có §5**; trục 1–4 theo khoá
`write_with` của nó — đây là những thể loại đã phải giám định thật trước khi kịp soạn phần viết.

| Hồ sơ | Trạng thái | Ghi chú |
|---|---|---|
| `essay.md` — bài luận, bài thi | `full` | hồ sơ mẫu, viết đầu tiên |
| `research.md` — nghiên cứu, báo cáo chuyên sâu | `full` | có cả khung IMRAD lẫn khung phân tích chính sách |
| `blog.md` — blog chia sẻ, thought leadership, bài mạng xã hội dạng dài | `full` | gộp blog kỹ thuật, blog kiến thức và blog chia sẻ vào một hồ sơ |
| `journalism.md` — báo chí, phân tích chuyên luận | `full` | |
| `novel.md` — tiểu thuyết, truyện dài kỳ | `full` | |
| `administrative.md` — công văn, tờ trình, quyết định cá biệt, biên bản | `full` | theo Nghị định 30/2020; phần khung tách khỏi thân bài |
| `commentary.md` — chính luận | `partial` | thể loại Việt Nam đặc thù |
| `thesis-proposal.md` — đề cương nghiên cứu sinh | `partial` | |
| `internship-report.md` — báo cáo thực tập | `partial` | |
| `teaching-initiative.md` — sáng kiến kinh nghiệm | `partial` | |

Bốn hồ sơ cuối là **mở rộng cột**, không phá ma trận: chúng có thật trong đời sống viết tiếng Việt và
đã có ca giám định thật, nên có mặt trước khi tới lượt soạn phần viết.

Muốn thêm một thể loại? Xem `docs/GENRES.md`.

---

## 3. Cài và gọi

### Cài

Cách dễ nhất: dán prompt trong [`GUIDE.vi.md`](GUIDE.vi.md#prompt-copy-dán) vào ứng dụng AI bạn đang
dùng, agent tự làm các bước dưới. Chạy được trên **Windows và macOS** (Linux cũng được, chưa kiểm).

**Claude Code — cài plugin** (terminal nào cũng được):

```bash
claude plugin marketplace add OPC-VN/agent-writing-studio
claude plugin install agent-writing-studio@agent-writing-studio
```

Plugin mang **cả cây repo** — skill, lệnh `/agent-writing-studio:*` và dữ liệu dùng chung ở `shared/`
(hồ sơ thể loại, quy tắc, schema) — nên không cần chép thư mục nào bằng tay. Codex, Antigravity và
Claude Desktop: xem [GUIDE — theo từng ứng dụng AI](GUIDE.vi.md#theo-từng-ứng-dụng-ai).

**Clone để phát triển, hoặc chạy thẳng từ checkout:**

```bash
git clone https://github.com/OPC-VN/agent-writing-studio
cd agent-writing-studio
python studio.py doctor        # macOS: python3.12 studio.py doctor
```

Mở **chính thư mục repo** trong ứng dụng AI; hướng dẫn cho agent nằm ở [`AGENTS.md`](AGENTS.md).
`studio.py` gồm `doctor` · `install` · `update` · `uninstall` · `migrate`, chạy bằng Python 3.10 trở lên;
nó chỉ dựng thư mục làm việc và **in** lệnh đăng ký plugin cho host, không tự sửa cấu hình host.
Gặp lỗi: [`docs/troubleshooting.md`](docs/troubleshooting.md).

Đến đây là dùng được. Có vài thư viện Python phụ trợ giúp xưởng **đo bằng máy** và **xuất file Word**,
nhưng chúng đều tuỳ chọn: không cài gì cả thì agent vẫn đọc, vẫn chấm, vẫn báo cáo được — script
trong repo chỉ là **lớp kiểm chứng**, không phải bộ não. Danh sách và lệnh cài ở [mục 9](#9-thư-viện-phụ-trợ-và-chạy-test).

### Gọi từng trục

Cách thường dùng: nói bằng tiếng Việt, agent tự chọn skill. Muốn chỉ chạy đúng một bước thì có
**bộ lệnh** ở mục kế tiếp.

| Muốn gì | Nói với agent | Trục chạy |
|---|---|---|
| Chuẩn bị viết | *"Tôi cần viết một bài luận về X. Dựng bối cảnh giúp tôi trước đã."* | Y1 |
| Viết nháp | *"Đã có `context.json` ở thư mục ca `bai-x`. Dựng dàn ý rồi viết nháp."* | Y2 |
| Phản biện | *"Chấm giúp bài này theo hồ sơ `research`, chỉ chỗ lập luận hổng."* | Y3 |
| Biên tập | *"Biên tập bản nháp này, giữ nguyên số liệu và trích dẫn."* | Y4 |
| Giám định | *"Bài nộp này có dấu hiệu AI viết không? Đọc và báo cáo."* | Y5 |

Nói rõ **thể loại** thì tốt (`essay`, `research`, `blog`, `journalism`, `novel`, `administrative`, `commentary`,
`thesis-proposal`, `internship-report`, `teaching-initiative`); không nói thì agent sẽ hỏi.

### Chạy lẻ từng bước bằng lệnh

> **Đổi tên lệnh ở bản 0.2.0.** Bảy lệnh đã đổi sang tên tiếng Anh và **tên cũ không còn**:
> `01-boi-canh` → `01-context` · `02-viet-nhap` → `02-draft` · `03-phan-bien` → `03-critique` ·
> `04-bien-tap` → `04-humanize` · `05-giam-dinh` → `05-audit` · `giao-docx` → `deliver-docx` ·
> `danh-sach` → `list`. Ai đã cài bản 0.1.x phải cập nhật plugin trước khi gõ tên mới; xem
> [CHANGELOG](CHANGELOG.md).

Bảy lệnh trong `commands/`, namespace `/agent-writing-studio:<lệnh>`. Mỗi lệnh **chỉ làm đúng một
bước**: thiếu sản phẩm của bước trước thì nó nói rõ thiếu file gì và lệnh nào sinh ra file đó, chứ
**không tự chạy lại cả chuỗi**.

| Lệnh | Trục | Làm gì | Cần đầu vào | Ra file |
|---|---|---|---|---|
| `/agent-writing-studio:01-context` | Y1 | phỏng vấn ý đồ, luận đề, độc giả, ràng buộc | — (bước đầu) | `context.json` |
| `/agent-writing-studio:02-draft` | Y2 | dàn ý theo số tầng của thể loại → chờ duyệt → viết văn xuôi | `context.json` | `draft.md` · `draft.meta.json` · `sentences.json` |
| `/agent-writing-studio:03-critique` | Y3 | chấm từng tiêu chí theo barem thể loại | `draft.md` · `sentences.json` | `critique.json` |
| `/agent-writing-studio:04-humanize` | Y4 | sửa về phía giọng tác giả, 3 chế độ đầu ra | `draft.md` · `sentences.json` | `polished.md` · `polish.diff.json` · sidecar provenance khi có bản tự khai |
| `/agent-writing-studio:05-audit` | Y5 | đọc mù → S/C → báo cáo; `audit` khi đủ ba file, còn lại `blind` | văn bản · `sentences.json` · cho `audit`: `draft.meta.json`, `draft.md` | `evidence.json` · `report.md` |
| `/agent-writing-studio:deliver-docx` | giao hàng | md → docx đúng quy cách Việt, đặt vào thư mục bạn chọn. Cột đầu ra mô tả chế độ giao đủ hồ sơ. Bản xem trước chỉ kèm hồ sơ đủ điều kiện. | `polished.md` | `<tên>.docx` + sidecar khi có bản tự khai |
| `/agent-writing-studio:list` | — | in chính bảng này, đọc động từ các file lệnh | — | — |

Bảng trên là bản chép cho người đọc README. **Nguồn thật là bảy file trong `commands/`** — lệnh
`list` đọc thẳng từ đó, nên nếu hai chỗ lệch nhau thì tin `list`.

### Giao bản docx

Bản giao hoàn chỉnh cho người đọc **mặc định là `.docx`**, không phải `.md`: giảng viên và biên tập
viên nhận bài bằng Word. Bảo agent *"giao bản docx vào thư mục D:/thu-muc-cua-toi"*, hoặc gõ lệnh
`/agent-writing-studio:deliver-docx` rồi đưa thư mục bạn muốn nhận bài.

Công văn, tờ trình, quyết định cá biệt và biên bản xuất được Word có khung thể thức theo Nghị định 30.

Bản Word giao chính thức chỉ có khi mọi phép kiểm đều đạt, còn không thì lệnh từ chối giao. Bạn có thể yêu cầu xuất riêng bản xem trước. Bản xem trước có khung ghi «BẢN XEM TRƯỚC, CHƯA KIỂM» ở chân trang. Chưa có ca dùng thử nào đi trọn từ lời giao đến bản giao chính thức; xem giới hạn trong [`CHANGELOG.md`](CHANGELOG.md).

Quy cách mặc định là chuẩn văn bản Việt phổ thông: **Times New Roman 13pt · giãn dòng 1,5 · lề trên
và dưới 2cm, trái 3cm, phải 2cm · heading đậm cỡ 14–16**. Bản tự khai nguồn gốc được chép sang **cạnh**
file docx khi có bản tự khai và chế độ giao cho phép. Bản xem trước chỉ kèm hồ sơ đủ điều kiện.

Bước này cần thư viện `python-docx` ([mục 9](#9-thư-viện-phụ-trợ-và-chạy-test)); thiếu thì script báo
đúng câu lệnh cần chạy chứ không lặng lẽ giao bản khác. Giới hạn đã biết: **bảng Markdown không được
dựng thành bảng Word** — bài có bảng thì dựng bảng trong Word sau.

> **Bản giao nằm ở thư mục của bạn, không nằm trong station.** `<trạm>` (`.writing`) là
> **xưởng cục bộ của agent**: mọi file làm việc ở lại đó. Bản giao ghi **chính xác vào thư mục bạn
> đang làm việc hoặc đã chỉ định** — không ai phải mò vào `.writing` để lấy bài.

### Chạy trọn chuỗi Y1 → Y5

Năm trục nối với nhau bằng **file**, không bằng trí nhớ hội thoại. Mỗi bài một **thư mục ca**:
mặc định là `workspaces/<tên-ca>/` ngay trong thư mục đang làm việc — mở chính thư mục repo thì đó là
`<repo>/workspace/`, Git bỏ qua toàn bộ; đã dựng station riêng (mục dưới) thì là
`<tên-ca>/` dưới đường do `python scripts/station_resolve.py slot work` trả về. Mỗi giai đoạn đọc sản phẩm của giai đoạn trước:

```
<thư-mục-ca>/bai-cua-toi/
├─ context.json                 Y1 → đề bài, luận đề, chân dung độc giả, con trỏ tài liệu nền
├─ draft.md                     Y2 → bản nháp
├─ draft.meta.json              Y2 → tự khai: câu nào máy viết, dàn ý đã duyệt chưa
├─ sentences.json               hệ đánh số câu dùng chung cho cả chuỗi (Y3/Y4/Y5 không tự đếm câu)
├─ critique.json                Y3 → điểm từng tiêu chí + danh sách việc phải sửa
├─ polished.md                  Y4 → bản đã biên tập
├─ polished.provenance.json     Y4 → bản tự khai nguồn gốc lưu trong ca để giao đủ hồ sơ (xem mục 5)
├─ polish.diff.json             Y4 → từng nhát sửa: vị trí, lý do, trước và sau
├─ evidence.json                Y5 → gói bằng chứng giám định
└─ report.md                    báo cáo cho người đọc
```

**Bài của người thật không vào Git.** Không đặt biến nào thì `workspaces/` là **workspace mặc định** —
nằm trong thư mục bạn mở, bị `.gitignore` chặn, không phải cấu hình gì. **Tuỳ chọn:** muốn dữ liệu sống
lâu hơn bản clone (nhiều máy, nhiều checkout) thì dựng một **station** riêng ngoài repo, trỏ bằng biến
môi trường `WS_AGENT_WRITING_STUDIO` (tên cũ `WRITING_STUDIO_DATA` vẫn chạy); hồ sơ giọng, bài mẫu và chân dung độc giả nên nằm trong kho tri thức
cá nhân (mục *Ba tầng, ba chỗ*):

```powershell
# Windows, đặt một lần cho tài khoản (mở cửa sổ mới sau khi chạy)
setx WS_AGENT_WRITING_STUDIO "$HOME\.writing"
```

```bash
# macOS / Linux — thêm vào ~/.zshrc hoặc ~/.bashrc rồi mở terminal mới
export WS_AGENT_WRITING_STUDIO="$HOME/.writing"
```

`python studio.py install` dựng sẵn ba thư mục bắt buộc bên dưới, chạy lại không đè gì.

```
<trạm>/
  work/<slug>/        thư mục từng ca chạy                      (bắt buộc)
  out/                bản giao                                  (bắt buộc)
  corpus/             bài hiệu chuẩn có provenance              (bắt buộc)
  writers/<slug>/     hồ sơ giọng + bài mẫu    — tuỳ chọn, chỉ khi không có kho tri thức
  audiences/<slug>/   chân dung độc giả        — tuỳ chọn, chỉ khi không có kho tri thức
```

### Nâng cấp từ 0.3.x: `.work/` → `workspaces/`

Bản 0.4.0 đổi tên workspace mặc định từ `.work/` sang `workspaces/`, cho giống các xưởng anh em.
Không có gì tự dời, không mất dữ liệu:

1. Repo chỉ có `.work/` thì xưởng **vẫn đọc nó**; `doctor` báo `data WARN` kèm lệnh cần chạy.
2. `python studio.py migrate` in kế hoạch (xem trước, không đổi gì). `python studio.py migrate --yes`
   đổi tên thư mục trong một bước và ghi nhật ký `workspaces/.studio-migrate.json`.
3. Hối hận thì `python studio.py migrate --undo --yes` trả lại `.work/`.
4. Có **cả hai** thư mục thì `doctor` báo `FAIL` và `migrate` từ chối — xưởng không tự gộp dữ liệu
   của bạn; cách xử lý ở [`docs/troubleshooting.md`](docs/troubleshooting.md).

Trạm (biến nào trong thứ tự dưới) vẫn thắng cả hai thư mục — thứ tự: `--station` → `WS_AGENT_WRITING_STUDIO` → `WRITING_STUDIO_DATA` (bí danh cũ, vẫn chạy) → cây trạm chung qua `scripts/station_resolve.py root` → `workspaces/` trong repo. Tên biến kho tri thức cũ (trước 0.3.0) không còn được
đọc — đặt `WRITING_STUDIO_KNOWLEDGE` (xem [CHANGELOG](CHANGELOG.md)).

### Ba tầng, ba chỗ

Repo này là **một** trong ba tầng. Biết ranh giới thì không ai nhét nhầm thứ vào chỗ sai.

1. **Repo** giữ **luật chung cho mọi người**: năm skill, hồ sơ thể loại, schema, script. Đã khử mọi
   tên riêng, và có hàng rào test chặn tên bò ngược vào.
2. **Kho tri thức cá nhân** (tuỳ chọn, ngoài repo; gốc đọc từ `WRITING_STUDIO_KNOWLEDGE` — không đặt thì bỏ qua tầng này)
   giữ **giọng và luật riêng của một người viết**: vai được đứng, chất giọng, kho chất liệu, điều cấm
   riêng, khuôn trình bày theo kênh đăng — và khi có kho thì cả hồ sơ giọng đo được, bài mẫu chính
   chủ, chân dung độc giả dạng máy đọc. Trục 1 chỉ **trỏ** vào đó qua `brain_pointers[]` của
   `context.json`, không chép nội dung vào repo. Không có kho này thì tầng 2 rỗng và studio vẫn chạy,
   chỉ là bài ra mang giọng mặc định của thể loại.
3. **Station** (`WS_AGENT_WRITING_STUDIO`, bí danh `WRITING_STUDIO_DATA`) giữ **ca chạy và sản phẩm**: thư mục từng ca, bản giao, corpus
   hiệu chuẩn. Hồ sơ giọng đo được, bài mẫu, chân dung độc giả **nên** nằm trong kho tri thức cá nhân
   khi có; không có thì ở station (`writers/`, `audiences/`); script và agent phân giải theo thứ tự
   kho tri thức → station → repo. Không có station thì mọi script lui về đường mặc định trong repo.

**Mặc định, mọi ca được tạo và mọi sản phẩm được sinh trong station.** Kho tri thức giữ **mọi thứ
mang danh tính người viết** — giọng, hồ sơ đo được, chân dung độc giả — để dùng lại ngoài xưởng viết.

Đường dẫn trong `brain_pointers[].path` tính từ **gốc kho tri thức**, lui về gốc dự án nếu không
khớp. `writer_profile_ref` (và `profile_used`) là đường **tương đối**, agent tự ghép theo thứ tự:
(1) gốc kho tri thức `WRITING_STUDIO_KNOWLEDGE` → (2) gốc station `<trạm>` → (3) gốc repo. Chuỗi
**không chứa `/`** là slug: `writers/<slug>/profile.yaml` ở (2), rồi `shared/writers/<slug>/profile.yaml`
ở (3). `null` = giọng mặc định thể loại. Không bao giờ ghi đường tuyệt đối.

Ai có pipeline sản phẩm khác — bản tin, kênh video, trang đăng bài — thì để pipeline đó đọc một
**bản dẫn xuất** từ kho tri thức của mình. Repo này không quy định chỗ đó, và cũng không cần biết.

Thứ tự ưu tiên của mọi script: **tham số dòng lệnh** → `WS_AGENT_WRITING_STUDIO` → `WRITING_STUDIO_DATA` → cây trạm chung `OPCOS_WORKSPACES` → đường mặc định cũ
trong repo (`shared/writers/`, `./workspaces/`). Không đặt biến thì repo vẫn chạy được — `.gitignore`
vẫn chặn `workspaces/`, `tests/fixtures/` và `shared/writers/**` làm lưới an toàn.

Ba cổng cứng trong chuỗi, qua được mới đi tiếp:

1. Y1 còn điều kiện chưa gỡ được → **dừng**, hỏi mục chưa hỏi, không chuyển sang Y2.
2. Y2 chưa được duyệt dàn ý → **không viết văn xuôi**.
3. Y4 phát hiện mình đã thêm hoặc bớt một dữ kiện → **trả lại bản gốc**, không sửa tiếp.

---

## 4. Cây thư mục

```
agent-writing-studio/
├─ README.md · README.vi.md     tổng quan tiếng Anh · file bạn đang đọc (bản đầy đủ)
├─ GUIDE.md · GUIDE.vi.md       cài đặt, theo từng ứng dụng AI, bài đầu tiên, một ca đi trọn năm trục
├─ AGENTS.md                    hướng dẫn chuẩn cho mọi agent — Codex và Antigravity đọc thẳng;
│                               .claude/CLAUDE.md là con trỏ một dòng cho Claude Code
├─ ECOSYSTEM.md                 repo này đứng ở đâu giữa các repo OpcOS khác
├─ CHANGELOG.md                 nhật ký thay đổi theo phiên bản
├─ studio.py                    doctor · install · update · uninstall · migrate (Python 3.10+)
├─ NOTICE · provenance.json     dữ liệu và thư viện bên thứ ba, kèm giấy phép
├─ LICENSE                      MIT
├─ CITATION.cff                 định dạng trích dẫn (nút "Cite this repository" trên GitHub)
├─ requirements-dev.txt         thư viện để chạy test
├─ .claude-plugin/ .codex-plugin/  manifest plugin cho Claude Code và Codex (cùng một phiên bản)
├─ .mcp.json                    máy chủ MarkItDown tuỳ chọn (đổi file sang Markdown cho trục 5)
├─ .github/                     CI Windows + macOS (Python 3.10 · 3.12 · 3.13) · CONTRIBUTING.md · mẫu issue
│
├─ skills/                      NĂM THƯ MỤC, CHÍN SKILL — nguồn duy nhất, plugin nạp từ đây
│  ├─ 01-context-architect/       Y1 · phỏng vấn bối cảnh, chân dung người viết và độc giả
│  ├─ 02-cowriter/                Y2 · dàn ý theo số tầng của thể loại → duyệt → viết → tự khai nguồn gốc
│  ├─ 03-critique/                Y3 · chấm từng tiêu chí, 13 lăng kính, 13 loại ngụy biện
│  ├─ 04-humanizer/               Y4 · biên tập về phía giọng tác giả, có vùng cấm sửa
│  └─ 05-forensics/               Y5 · router giám định + tài liệu chống báo oan
│     ├─ 05a-reading/               đọc mù, gán nhãn từng câu, mỗi nhận định kèm phản chứng
│     ├─ 05b-scoring/               tính S và C sau khi bản đọc đã khoá
│     ├─ 05c-reporting/             viết báo cáo: vị trí, cách sửa, câu hỏi xác minh
│     ├─ 05d-calibration/           dựng bộ bài mẫu, đo tỷ lệ báo oan, chỉnh ngưỡng
│     ├─ references/                11 tài liệu dài của trục 5
│     └─ scripts/                   extract · vi_segment · counters · report
│     (mỗi skill: SKILL.md ≤550 từ + references/ tài liệu dài + scripts/ + assets/)
│
├─ commands/                    BẢY LỆNH chạy lẻ từng bước — /agent-writing-studio:<lệnh>
│                              số đầu tên lệnh = số trục; deliver-docx và list ngoài trục
│
├─ shared/                      DỮ LIỆU DÙNG CHUNG — nhiều skill cùng đọc một nguồn
│  ├─ genres/                     10 hồ sơ thể loại + _schema.md (hợp đồng hình dạng file)
│  ├─ schemas/                    context · draft · critique · polish · provenance · review-manifest
│  ├─ rules/                      quy tắc máy đọc được: 33 dấu hiệu tiếng Việt, bảng chấm điểm, quy cách chữ
│  ├─ references/                 hướng dẫn chọn chuẩn chữ cho bài tiếng Việt
│  ├─ scripts/                    script dùng lại: đo, đối chiếu, dựng hồ sơ, xuất docx, tìm trạm
│  └─ writers/                    CHỈ schema + hướng dẫn; hồ sơ người thật ở kho tri thức hoặc station
│
├─ docs/                        MỌI TÀI LIỆU CHI TIẾT — index.vi.md là mục lục
│  ├─ index.md · index.vi.md      mục lục tài liệu (tiếng Anh · tiếng Việt)
│  ├─ ARCHITECTURE.md             kiến trúc: vì sao 5 skill chứ không 25, ai đọc gì của ai
│  ├─ SCORING.md                  thang điểm S và C, cách đo thang đó, mẫu báo cáo giám định
│  ├─ GENRES.md                   cách soạn một hồ sơ thể loại mới
│  ├─ VISION.md                   tầm nhìn gốc của chủ repo (ma trận 5×5)
│  ├─ commands.md                 bảng mọi lệnh, sinh từ commands/
│  ├─ troubleshooting.md          lỗi hay gặp và cách xử lý
│  ├─ samples/                    một ca mẫu tổng hợp kèm bản chấm kỳ vọng, doctor kiểm offline
│  ├─ media/                      ảnh cho README, trang web và ảnh xem trước khi chia sẻ
│  └─ index.html · install/ · site.json  trang GitHub Pages (giới thiệu và cài đặt)
│
└─ tests/                       canh cấu trúc skill, hình dạng dữ liệu, liên kết, ranh giới public
   ├─ forensics/                  hành vi trục 5 (có từ bản v1)
   ├─ genres/                     hồ sơ thể loại đúng schema, slug khớp hai chiều
   ├─ shared/                     schema, quy tắc, trạm, giao docx, hàng rào de-name
   ├─ skills/                     bốn trục viết + kịch bản nghiệm thu dạng văn bản
   └─ fixtures/                   schema manifest bộ bài hiệu chuẩn — bài mẫu GITIGNORED
```

`skills/`, `shared/`, `shared/writers/`, `tests/`, `tests/fixtures/` và `docs/samples/` có `README.md`
riêng nói thư mục chứa gì và dùng khi nào; `commands/` tự mô tả qua [`docs/commands.md`](docs/commands.md).

Hai thứ **không có trong cây này**: thư mục ca và corpus nằm ở `workspaces/` (Git bỏ qua) hoặc
station `<trạm>`, hồ sơ người viết ở kho tri thức hoặc station — đều ngoài Git (xem mục 3); còn nhật ký làm việc của xưởng — spec, danh sách task,
nhật ký cổng duyệt, sổ đo thô của từng đợt xây — chỉ nằm trên máy tác giả, vì đó là ghi chép quy
trình chứ không phải tài liệu người dùng. Những kết luận đáng giữ từ đó đã được viết lại vào README
và `docs/`.

---

## 5. Ranh giới đạo đức — phần quan trọng nhất của repo này

Repo này vừa **viết** (trục 2, trục 4) vừa **giám định nguồn gốc** (trục 5), bằng **cùng một danh mục
dấu hiệu**. Đó là một xung đột lợi ích có thật, và chúng tôi đã đo nó thay vì hứa suông.

### Phép thử: cho studio viết một bài 100% bằng máy, rồi bắt chính studio chấm mù

Ca `ca-mau-01`, ngày 30/08/2026 — số liệu thô đầy đủ ở sổ đo nội bộ của đợt xây:

- Trục 2 viết trọn bài, **không một chữ nào của người**, và tự khai đúng như vậy.
- Trục 5 chấm **mù**, do một model khác (Codex, không phải model đã viết), chỉ nhìn thấy bản văn chứ
  không nhìn thấy bản tự khai.

Kết quả:

| Đo cái gì | Con số |
|---|---|
| Điểm dấu hiệu S | **2/100** → nhãn `low_signal`, nghĩa là *không làm gì, không lưu hồ sơ nghi vấn* |
| Câu bị đánh dấu ở mức **NOTE** (đáng ghi chú) | **2/45 = 4,4%** |
| Câu bị đánh dấu ở mức **FLAG** (đáng nghi) | **0 = 0%** |
| Bắt oan câu của người | 0 — nhưng bài không có câu nào của người để mà oan |
| Lớp đếm tự động (0 gọi mô hình) | **0 tín hiệu** |

*(Con số 4,4% tính trên 45 câu — cách đếm câu tại thời điểm đo. Sau đó một lỗi nuốt câu ngắn đã được
sửa và bài có 47 câu; tính lại là 2/47 = 4,3%. Chúng tôi giữ con số gốc kèm ghi chú thay vì làm tròn
cho đẹp. Số 4,4 % đo khi bộ tách câu còn bỏ câu < 15 ký tự (nay `vi_segment.py` giữ mọi câu):
đo lại trước khi trích.)*

### Đọc con số này cho đúng

Một bài **100% do máy viết**, đi qua đúng quy trình của studio, được chính studio chấm mù, cho kết quả
**"không có dấu hiệu"**. Đó **không** phải lỗi cài đặt. Trục 2 tránh đúng danh mục mà trục 5 dùng để
soi — cùng một file `vi-ai-tells.json`, một danh sách dùng theo hai chiều. Văn viết bằng cách tránh
danh sách thì danh sách ấy không thấy nó. Đây là **hằng đẳng thức, không phải một lỗ hổng bị lợi dụng**.

Vậy nên hai luật:

> **Trên văn đã đi qua studio này, `low_signal` khi chấm mù là KẾT QUẢ KỲ VỌNG, không phải bằng chứng.**
> Ai đọc điểm thấp thành "bài này do người viết" là đọc sai.

> **Liêm chính dựa vào bản tự khai nguồn gốc** (`draft.meta.json` và `polished.provenance.json`), chứ không dựa vào điểm của máy giám định.
> Bản tự khai (*provenance*) ghi câu nào máy viết, câu nào người viết và bài đã qua biên tập máy hay chưa.
> Khi giao có kiểm, chỉ chế độ `full` bắt buộc đặt một bản hồ sơ (*sidecar*) cạnh Word. Thiếu bản này ở chế độ `full` là khiếm khuyết quy trình.
> Với `document-only` và `author-original`, giao riêng Word và lưu hồ sơ trong ca là đúng quy trình.
> Trong mọi trường hợp, việc thiếu hồ sơ cạnh bản Word không phải bằng chứng về nguồn gốc.

Vì thế trục 5 có **hai chế độ**, và chọn nhầm chế độ là đọc nhầm kết quả. Chế độ không do người
dùng nhớ mà do thư mục ca quyết. Lệnh `05-audit` cần đủ `draft.meta.json`, `draft.md` và `sentences.json`
để chạy `audit`. Thiếu tệp đối chiếu hoặc gõ `--blind` thì chạy `blind`.

| Chế độ | Bật khi nào | Nhìn thấy gì | Dùng để làm gì |
|---|---|---|---|
| `blind` | thiếu tệp đối chiếu, hoặc gõ `--blind` | chỉ bản văn và hệ đánh số câu | tài liệu **từ ngoài** vào; hiệu chuẩn; đối chứng độc lập |
| `audit` | đủ `draft.meta.json`, `draft.md` và `sentences.json` | thêm bản tự khai và bản nháp để đối chiếu **sau khi** khóa bản đọc mù | văn **từ chính studio**: đối chiếu bản tự khai với văn bản, báo câu chưa khai |

Chế độ `audit` trả về **báo cáo liêm chính**, không trả về điểm. Đó mới là câu hỏi đúng: *bản tự khai
có khớp với bản văn không*, chứ không phải *máy có đoán ra được không*.

### Bốn luật còn lại, không thương lượng

| | |
|---|---|
| **Không đầu ra nào đủ để kỷ luật một người** | Mọi kết quả là đầu vào cho một cuộc trao đổi, không phải một phán quyết |
| **Mọi nhận định phải kèm phản chứng** | Không nghĩ ra được một lời giải thích vô tội cho câu đó thì bỏ nhận định đi |
| **Văn hành chính Việt Nam vốn công thức** | "Trong bối cảnh…", "đóng vai trò quan trọng", bố cục "kết quả – tồn tại – phương hướng" là **văn phong được dạy trong trường**, có trước khi có mô hình ngôn ngữ. Mật độ sáo ngữ đo *thể loại*, không đo *nguồn gốc* |
| **Trục 4 không phải dịch vụ né máy chấm** | Nó chỉ chạy trên bản thảo đã biết nguồn gốc. Bản tự khai ghi rõ bài đã qua biên tập máy; khi giao có kiểm, hồ sơ được lưu trong ca và chỉ đi kèm Word ở chế độ `full` |

Hai con số nên nhớ trước khi tin bất kỳ máy dò AI nào:

> GPT-4 khi được bảo làm giám định viên: nhận đúng 97–100% văn AI, nhưng **gắn nhầm hơn 95% văn NGƯỜI
> thành AI** (arXiv 2308.01284, SIGKDD Explorations 2024).
>
> Bảy công cụ dò AI thương mại phân loại nhầm **61,22%** bài TOEFL của người không nói tiếng Anh bản
> ngữ thành AI (arXiv 2304.02819, *Patterns* 2023).

Cả repo này được thiết kế xung quanh hai con số đó.

---

## 6. Bảng thuật ngữ

| Thuật ngữ | Nghĩa |
|---|---|
| **trục** (Y1…Y5) | một trong năm giai đoạn quy trình; mỗi trục là một skill |
| **hồ sơ thể loại** | file `shared/genres/<slug>.md` có 5 mục — dữ liệu về một loại hình viết |
| **`full` / `partial`** | hồ sơ có đủ 5 mục / chỉ có §5 (trục 1–4 theo `write_with`) |
| **S** | *điểm dấu hiệu*, thang 0–100: dấu hiệu trong bài **mạnh** đến đâu. **Không phải xác suất bài do AI viết** — không có mô hình xác suất nào phía sau |
| **C** | *độ phủ*, tính bằng phần trăm: dấu hiệu **phủ bao nhiêu phần** nội dung. S cao C thấp = dấu hiệu dồn một chỗ; S thấp C cao = nhiều khả năng đang đo văn phong thể loại |
| **`low_signal` / `worth_reviewing` / `priority_check`** | ba nhãn hành động theo S: không làm gì / giảng viên xem lại trong ngữ cảnh / mời trao đổi và xin bản nháp |
| **G1 · G2 · G3 · G4** | bốn **họ dấu hiệu**. G1 khuôn hình thức (cấu trúc câu, đoạn, danh sách dựng sẵn) · G2 từ vựng và cú pháp (cụm đệm, danh từ hoá) · G3 dẫn chứng (nguồn, số liệu, phản đối) · G4 giọng và lập trường (thổi phồng, hứa hẹn, giả thẳng thắn) |
| **FLAG / NOTE / PLAIN / SKIP** | bốn nhãn gán cho **từng câu** khi đọc mù: đáng nghi / đáng ghi chú / bình thường / không xét (câu quá ngắn, trích dẫn, tiêu đề) |
| **tell** | một **dấu hiệu** cụ thể có tên và mã (T01…T38), kèm ví dụ tiếng Việt **và** phản chứng — một câu văn người hoàn toàn hợp lệ chứa đúng dấu hiệu đó. Danh mục ở `shared/rules/vi-ai-tells.json` |
| **`candidate` / `calibrated`** | trạng thái của một tell. `candidate` = đã có ví dụ và phản chứng, dùng được cho trục 4 nhưng **cấm** dùng để tạo nghi vấn ở trục 5. `calibrated` = đã đo trên bộ bài có nguồn gốc biết trước |
| **lăng kính** | một cách đọc bài có tên, có câu hỏi và có bằng chứng bắt buộc phải trưng ra. 13 lăng kính, ví dụ `fallacy_scan` (soi ngụy biện), `pacing_curve` (nhịp truyện), `balance_check` (đã hỏi đủ các bên chưa) |
| **`genre_baseline`** | danh sách tín hiệu **bình thường ở thể loại này**. Nó chỉ dùng để **hạ** nghi vấn, không bao giờ để tạo thêm. Đây là hàng rào chống báo oan quan trọng nhất trong repo |
| **provenance** | bản tự khai nguồn gốc ghi câu nào máy viết và bài đã qua biên tập máy hay chưa. Khi giao có kiểm, hồ sơ được lưu trong ca và chỉ đi kèm Word ở chế độ `full`. |
| **`sentence_id`** | mã câu (`s0001`, `s0002`…) do studio ghi vào `sentences.json`, sinh từ bản văn cuối, sinh lại khi bản văn đổi. Cả ba giai đoạn sau dùng chung mã đó; **tự đếm câu lại là sai** — ba hệ đánh số khác nhau đã từng làm hỏng một lần đối chiếu |
| **chấm mù** | người chấm không được xem bản tự khai và không được nhận câu hỏi mớm, cho tới khi đã khoá kết quả |

---

## Hệ sinh thái OpcOS

agent-writing-studio là một studio của **OpcOS** — hệ sinh thái chung gồm các plugin agent: *team* lo
việc của một phòng ban, *studio* làm một loại sản phẩm. Repo **cài riêng và chạy độc lập** được: không thứ gì
trong repo cần OpcOS (bộ chuyển tài liệu MCP trong `.mcp.json` là tuỳ chọn: cần đường runtime đặt như GUIDE hướng dẫn). Cài cùng OpcOS thì xưởng tự tìm trạm qua
`python scripts/station_resolve.py root` và repo team giao việc kèm `--out <thư mục dự án>`; bản giao
nằm trong thư mục đó, kèm một dòng `DELIVERY` trong `PROJECT.md` (thư mục riêng thường chỉ nhận `.docx`). Vai và bàn giao:
[`ECOSYSTEM.md`](ECOSYSTEM.md). Tìm hiểu OpcOS: <https://opc-vn.github.io/opcos/>.

## 7. Ghi nhận nguồn

Repo này **không vendor, không chép code** từ nguồn nào. Nó *đọc để chưng cất phương pháp*, rồi tự
viết lại bằng tiếng Việt với ví dụ tiếng Việt — có tham khảo ý tưởng từ cộng đồng mã nguồn mở, và sổ
nguồn chi tiết (lấy gì, không lấy gì, SHA đã ghim) giữ ở xưởng, không nằm trong repo này.

Repo này không mang theo dữ liệu bên thứ ba.

Danh sách đầy đủ — thư viện tuỳ chọn và giấy phép của từng thứ — ở
[`NOTICE`](NOTICE) và [`provenance.json`](provenance.json) (test `tests/shared/test_provenance.py` canh).

### License & trích dẫn

Repo này phát hành theo **giấy phép MIT** — nguyên văn ở file [`LICENSE`](LICENSE), *Copyright 2026
Nguyễn Quang Đức*. Nói bằng tiếng Việt thường: bạn được **dùng, sửa, phân phối lại và bán** phần mềm
này cho mục đích gì cũng được, kể cả thương mại, không phải xin phép và không phải trả tiền. Ràng
buộc **duy nhất**: mọi bản sao hay bản phái sinh phải **giữ nguyên copyright notice và permission
notice** — đừng gỡ chúng khỏi file `LICENSE`.

Ngoài nghĩa vụ đó, tác giả **đề nghị nhưng không ràng buộc**: nếu công trình của bạn dựa trên repo
này, xin dẫn về nó — trang dự án: <https://github.com/OPC-VN/agent-writing-studio>. Định dạng trích dẫn có sẵn ở [`CITATION.cff`](CITATION.cff) — trên GitHub bạn bấm
nút *Cite this repository* ở cột phải là ra sẵn bản APA và BibTeX.

---

## 8. Trạng thái trung thực — những gì repo này CHƯA làm được

Bốn điều dưới đây không phải "việc còn lại trong backlog". Chúng là **giới hạn cần biết trước khi tin
bất cứ con số nào** ở trên.

1. **Chưa có bộ bài mẫu để hiệu chuẩn — 0/33 dấu hiệu ở trạng thái `calibrated`.**
   `shared/rules/vi-ai-tells.json` có 33 mục: 32 `candidate` (đã có ví dụ và phản chứng, nhưng chưa
   đo trên bài có nguồn gốc biết trước) và 1 `needs_corpus` (chưa đủ cơ sở để viết cả ví dụ).
   Chưa dấu hiệu nào trong danh mục được hiệu chuẩn, nên danh mục chỉ dùng
   để **hạ** nghi vấn. Cờ nặng chỉ đặt khi dấu hiệu đứng thành cụm (từ hai họ trong một đoạn, hoặc một họ
   lặp từ ba lượt), và mọi con số phải ghi «chưa hiệu chuẩn».
   Trục 5 vẫn không kết luận ai viết. `tests/fixtures/` hiện còn rỗng, và ngưỡng trong
   `docs/SCORING.md` là **mốc tham chiếu với n rất nhỏ (1–3 văn bản)**, không phải phân vị của một
   cohort thật.

2. **Hồ sơ giọng của chủ repo đã `ready` từ 5 bài chính chủ (09/2026); ngưỡng ≥3 bài vẫn là luật cho
   mọi hồ sơ mới.** `profile_build.py` cần **≥3 bài đã xác nhận chính chủ** mới cho ra một hồ sơ dùng
   được; dưới ngưỡng đó hồ sơ ở trạng thái `draft` — trục 2 và trục 4 chỉ được dùng nó **như gợi ý**,
   không được ép câu theo nó.

3. **Con số 83% / 58% là bằng chứng đầu tiên, không phải bằng chứng thống kê.** Trục 3 chấm một bài
   hội thảo thật rồi đối chiếu với phiếu phản biện của hội đồng: trong 6 điểm hội đồng nêu mà tác giả
   chưa sửa, trục 3 bắt trọn 2, bắt một phần 3, sót 1 → **5/6 = 83%** nếu tính bắt-một-phần,
   **3,5/6 = 58%** nếu tính nửa. Qua ngưỡng 50% ở cả hai cách tính, và trục 3 còn tìm thêm 4 điểm hội
   đồng không nêu. Nhưng đó là **một ca, một người chấm, không mù** — n = 1.

4. **Nguồn gốc do người tham gia khai.** Bản giao có `--review` kiểm mã nội dung, số câu và
   tỷ lệ theo khai báo. Công cụ không xác minh được lịch sử trước khi nhận tệp hoặc tính xác thực
   của từng nhận xét. Chuyển định dạng riêng không xác nhận đã phản biện.

---

## 9. Thư viện phụ trợ và chạy test

Xưởng chạy được khi không cài gì thêm. Cài mấy thư viện dưới đây thì có thêm **lớp đo bằng máy** và
**xuất file Word** — đều nhẹ, đều chạy CPU, không cần card đồ hoạ:

```bash
pip install underthesea python-docx pymupdf jsonschema pyyaml
```

`underthesea` đáng cài nhất: tiếng Việt không tách từ bằng khoảng trắng, thiếu nó thì các bộ đếm tự
hạ độ tin cậy của chính mình. `python-docx` là thứ cần cho bước giao bản `.docx`.

Test thì dành cho người sửa repo, không dành cho người dùng. Cần **Python 3.10** trở lên (CI đo 3.10,
3.12 và 3.13 trên Windows và macOS):

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -q
python -m unittest discover -s tests -t .
```

Hai runner phải cho **cùng một con số** (con số đổi mỗi lần thêm luật — cứ chạy để biết số hiện tại,
tài liệu không ghi cứng). Test không kiểm "văn hay"; nó kiểm những thứ hỏng thì im lặng: skill có
đúng tên và ≤550 từ không, hồ sơ thể loại có đủ mục không, slug thể loại có khớp hai chiều không,
liên kết nội bộ có gãy không, nguồn ngoài có bị ghi sai license không. Chi tiết:
[`tests/README.md`](tests/README.md).

---

## 10. Tác giả

**Nguyễn Quang Đức** — nhà sáng lập, CEO KPIM và đồng sáng lập COMPA Class; chuyên gia Data/AI và giảng viên công nghệ tại Việt Nam.

Website: https://opc-os.one/ · GitHub: [OPC-VN](https://github.com/OPC-VN) · Liên hệ: ducnguyen.ams@gmail.com

Khai thác hay phát triển tiếp thì xem mục 7, tiểu mục *License & trích dẫn*.

**Trang web giới thiệu:** xem bản đã đăng ở https://opc-vn.github.io/agent-writing-studio/, hoặc mở
`docs/index.html` bằng trình duyệt.

---

**License:** **MIT** — file [`LICENSE`](LICENSE) đã có trong repo, Copyright 2026 Nguyễn Quang Đức.
Cùng chuẩn với hai repo anh em `agent-design-studio` (hình ảnh) và `agent-voice-studio` (giọng nói) —
ba repo nối với nhau bằng **file**, không import code chéo nhau.
