# Nhật ký thay đổi

Chỉ ghi thứ **người dùng repo nhìn thấy**: tên lệnh, tên file, hợp đồng dữ liệu, hành vi mặc định.
Chi tiết thiết kế và lý do nằm ở tài liệu tương ứng, không chép lại ở đây.

## [0.10.0] — 2026-12-29

- Bản Word mặc định và bản Word hành chính đều dùng khổ A4. Trước đây tệp theo khổ Letter có sẵn của thư viện tạo Word.
- Thêm thể loại văn bản hành chính cho công văn, tờ trình, quyết định cá biệt và biên bản. Bước 01 hỏi loại văn bản, bên ban hành, người ký, quyền ký, nơi nhận và căn cứ khi cần. Thiếu mục bắt buộc thì dừng trước khi viết.
- Xuất Word có thêm `--layout nd30` theo cách trình bày của Nghị định 30/2020/NĐ-CP và `--layout-data` nhận tệp JSON chứa dữ liệu khung theo loại văn bản, như tên cơ quan, số, trích yếu, người ký và nơi nhận. Xưởng tự in Quốc hiệu và Tiêu ngữ. Tệp khung theo `shared/schemas/layout-data.schema.json`. Bản xem trước có khung in «BẢN XEM TRƯỚC, CHƯA KIỂM» cuối mỗi trang.
- Kiểu `nd30` nhận cú pháp Markdown hẹp hơn và từ chối thay vì bỏ chữ. Lệnh cũng từ chối khi thân bài lặp nhãn, số hoặc ngày của khung. Với dòng trùng chức vụ, họ tên, tên cơ quan, trích yếu không kèm nhãn «V/v», thẩm quyền hoặc tên loại, lệnh chỉ nhắc và nêu số dòng nếu nhận diện được dòng đó thuộc cùng một câu với chữ xung quanh. Phép nhận diện có thể nhầm. Bỏ qua lời nhắc thì dòng chép thừa có thể nằm trong Word.
- Giao có kiểm đối chiếu cả phần khung. `reading.json` và `review-manifest.json` phải có cùng `layout_data_sha256` với tệp khung. Khi giao có khung, lệnh chặn một số ký tự điều khiển, khóa lặp trong dữ liệu khung và các dấu hiệu ẩn chữ Word đã nhận diện. Hồ sơ phải thuộc thể loại `administrative` với `structure_id` khớp loại văn bản. Chế độ `author-only` không giao kèm khung.
- Biên nhận của kiểu `nd30` có `layout.name` và, khi có khung, `layout.data_sha256`. Không dùng lại hồ sơ đã có `layout` cho lần giao khác.
- Khi biên tập, nếu có nhật ký sửa hợp lệ thì bộ kiểm tìm số mới trong từng nhát, đồng thời cảnh báo số tăng lần xuất hiện trên toàn bài. Phép so vẫn có thể bỏ sót hoặc báo nhầm, nên người viết phải đối chiếu số quan trọng.
- Thêm hướng dẫn chọn chuẩn chữ cho dấu thanh, viết hoa, số và ngày, kèm bảng quy tắc có nguồn. Bài có sẵn giữ cách đặt dấu và i/y của tác giả. Chưa có lệnh tự soi lỗi khoảng trắng, dấu hay cách viết số và ngày, nên người viết phải tự soát.
- Hồ sơ độc giả có `unconfirmed_fields` ghi các mục còn thiếu hoặc chưa được xác nhận, và chấp nhận giá trị chưa biết. Gọi lại bước 01, 02 hoặc 04 thì phải mở từng phiếu chấm, phiếu đọc hiện có rồi báo trạng thái từng việc. Việc thiếu người phụ trách được phân theo nội dung. Khi kiểm lại, giữ phiếu cũ, khóa phiếu mới rồi cập nhật hồ sơ giao.
- Giám định chế độ `audit` cần đủ `draft.meta.json`, `draft.md` và chỉ mục câu của bản được đọc. Chỉ mục thiếu hoặc bài đã đổi thì sinh lại chỉ mục. Thiếu bản nháp hoặc bản tự khai thì chạy `blind` và ghi giới hạn.

### Giới hạn đã biết

- Chưa có ca dùng thử nào đi trọn từ lời giao đến bản Word có biên nhận. Hai lượt dùng thử ngày 2026-12-28 không đạt tiêu chí dùng được thật.
- Phiếu đọc còn câu hỏi mà người dùng chưa trả lời được thì lệnh giao vẫn từ chối. Lúc đó chỉ có bản xem trước, chưa qua phép kiểm khi giao.
- Bảng viết bằng Markdown bị dồn thành một đoạn chữ khi xuất Word, lệnh không cảnh báo riêng. Nếu dựng lại bảng trong Word, bản đã sửa không còn khớp biên nhận ban đầu.
- Phép kiểm khi giao so chữ và cấu trúc, không so màu hay cỡ chữ. Người giao cần mở Word xem lại.

### Phải làm gì khi nâng từ 0.9.0

- Nếu bạn dùng khổ giấy khác A4, đổi lại khổ và kiểm ngắt trang trong Word sau khi xuất.
- Nếu phần mềm của bạn đọc hồ sơ độc giả, cập nhật để nhận `unconfirmed_fields`, trình độ `unknown` và giá trị «chưa có thông tin».

## [0.9.0] — 2026-12-27

- Giám định có thêm nhãn `insufficient_calibration` khi chưa có căn cứ hiệu chỉnh cho cặp ngôn ngữ và thể loại. Báo cáo vẫn nêu nhận xét định tính. Với nhãn này, khuôn bắt buộc điểm dấu hiệu, độ phủ, các khoảng tương ứng và điểm từng câu là `null`, nghĩa là chưa tính. Công cụ dựng báo cáo từ chối điểm cho bài ngoài tiếng Việt vì chưa có hồ sơ hiệu chỉnh dạng máy đọc. Các khoảng được in phải có đủ hai cận, đúng thứ tự và chứa điểm tương ứng.
- Công cụ dựng báo cáo chỉ in nhãn bịa nguồn đã xác minh khi có ít nhất một nguồn cụ thể được ghi là đã có người kiểm. Hướng dẫn giám định chỉ yêu cầu tác giả trưng nguồn ở mức cần kiểm tra ưu tiên hoặc khi đã có nguồn bịa được xác minh. Hàm tính điểm từ chối kết quả đọc thiếu điểm nhóm.
- Hướng dẫn giám định yêu cầu tiếp tục đọc khi chưa xác định được thể loại, chọn thể loại tạm theo tên tệp và tiêu đề rồi ghi rõ trong phần giới hạn. Trong lúc chưa xác nhận, báo cáo không cộng điểm nghi vấn do thiếu mục bắt buộc của thể loại hoặc do thiếu trải nghiệm riêng.
- Bảng điểm giám định 3.1 làm rõ cách chấm khi thiếu các mục của thể loại. Nếu đủ mọi mục chính, thiếu một hay nhiều mục phụ đều tính 8 điểm.
- Bộ đếm kiểu đặt dấu thanh dùng chung cho giám định và hồ sơ giọng. Phép đếm chuẩn hóa Unicode và chỉ xét âm tiết mở có vần `oa`, `oe`, `uy`, bỏ qua trường hợp sau `q`. Số đếm có thể khác bản trước dù văn bản giữ nguyên.
- Bản tự khai hỗ trợ `writing_mode` để ghi tác giả tự viết (`author-only`), cùng viết (`co-writing`) hoặc để AI soạn (`ai-drafting`). Ở chế độ tác giả tự viết, cần hỏi nếu chưa có xác nhận và chỉ lập bản khai sau khi tác giả xác nhận mọi câu đều do người viết và sửa. Bản khai này để trống danh sách câu máy và bỏ hai ô về dàn ý.
- Thể loại mới có hướng dẫn giám định có thể dùng `write_with` để mượn hướng dẫn chuẩn bị, viết, phản biện và biên tập của một thể loại đã có đủ hướng dẫn. Báo cáo vẫn ghi thể loại gốc và người dùng được báo khi dùng hướng dẫn thay thế.
- Khi biên tập, bộ kiểm tra so giá trị số sau khi chuẩn hóa dấu phân cách và giữ riêng cách viết mơ hồ. Cảnh báo số khiến lệnh trả mã 1 nếu không có lỗi chặn, để người dùng kiểm tra lại. Lỗi làm bản sửa không thể nhận trả mã 2.
- Sau biên tập, hướng dẫn yêu cầu chấm lại ở phiên mới và đọc độc lập đúng bản cuối trước khi giám định rồi giao Word. Công cụ giao có kiểm tra đối chiếu mã nội dung của hai phiếu với bản giao. Khi biên tập bài ngoài chưa có bản tự khai, lệnh giao Word chỉ hướng dẫn xuất bản xem trước và nêu rõ phần chưa kiểm.
- Giao Word ở chế độ `author-only` yêu cầu tác giả xác nhận không câu nào do máy viết hay sửa và gắn lời xác nhận với mã băm của bản giao. Lệnh từ chối nếu thiếu xác nhận, xác nhận chưa rõ hoặc nội dung đã đổi. Bản xem trước vẫn xuất Word và nêu lý do khi bỏ hồ sơ khai toàn bộ do người viết, có JSON lỗi hoặc tỷ lệ không hợp lệ. Bỏ hồ sơ `author-only` kể cả khi không khai tỷ lệ. Hồ sơ khác không khai tỷ lệ được chép nguyên byte khi là đối tượng JSON hợp lệ và phần `origin`, nếu có, là đối tượng.
- Ví dụ giả định phải được ghi rõ là giả định, gọi người theo vai trò và ghi nhãn ngay cạnh số liệu giả định.
- Đã bỏ ba tệp của bộ công cụ gồm hướng dẫn tích hợp phản hồi dự án, kho thành ngữ dùng khi biên tập và tài liệu ca mẫu giám định.

### Phải làm gì khi nâng từ 0.8.1

- Nếu có hồ sơ thể loại riêng chỉ gồm phần giám định, thêm `write_with` trỏ đến hồ sơ có đủ hướng dẫn. Các thể loại đi kèm bản mới đã có mục này.
- Nếu dùng lại chân dung độc giả cũ để chạy bước đọc thử, bổ sung các thông tin còn thiếu về mức am hiểu, điều đã biết và chưa biết, khó khăn, kỳ vọng, lý do bỏ đọc và kênh đọc. Mẫu bài luận đi kèm bản mới đã bổ sung các mục này.
- Nếu phần mềm của bạn đọc kết quả giám định, cập nhật để nhận nhãn `insufficient_calibration` và chấp nhận `null` ở các ô điểm tương ứng. Nếu báo cáo cũ có điểm cho một thể loại chưa có hồ sơ hoặc một ngôn ngữ khác tiếng Việt chưa được hiệu chỉnh, chạy lại giám định trước khi dựng báo cáo.
- Bản tự khai theo khuôn cũ vẫn hợp lệ khi thiếu `writing_mode` và có đủ hai ô về dàn ý.
- Khi giao `author-only` từ ca cũ, xin tác giả xác nhận bản cuối rồi thêm `author_confirmation` với mã băm tương ứng. Ca cùng viết hoặc để AI soạn vẫn dùng được kế hoạch cũ.

## [0.8.1] — 2026-12-21

- Đồng bộ khuôn `scripts/station_resolve.py` từ create-repo (OpcOS SPR-232): `--help` không vỡ khi console không UTF-8; `studio.local.json#station` nhận đường tương đối (giải theo gốc repo) và `~`; API trong tiến trình có `ignore_station_env`.

## [0.8.0] — 2026-12-20

- Workspace trong repo (khi không có trạm) đổi tên `workspace/` → `workspaces/`, cùng tên với các repo OpcOS khác.
- `python studio.py migrate` dời `workspace/` (và `.work/` cũ hơn) sang `workspaces/` bằng một lần đổi tên, có `--undo`. Chưa dời thì studio vẫn đọc thư mục cũ, `doctor` báo WARN.
- Cài cùng OpcOS không đổi: trạm vẫn là `<OPCOS_WORKSPACES>/_STUDIOS/agent-writing-studio`.

## [0.7.0] — 2026-12-18

- Ba chế độ viết, giữ nguyên bản tác giả, ghi đóng góp riêng với tỷ lệ câu.
- Phản biện và đọc độc lập theo mã nội dung. Rà căn cứ, mạch văn, quyết định thí điểm và biến đổi nghĩa.
- `export_docx.py --review` đối chiếu hồ sơ và đọc lại Word. Hỗ trợ giao đủ hoặc chỉ giao Word theo điều kiện công bố. Bản đã giao được bảo vệ khỏi ghi đè.
- Tách cảnh báo đã hết, loại thư mục tài liệu khỏi phép đếm danh sách, đặt ngày tạo Word theo lần xuất.

## [0.6.1] — 2026-12-16

- **SPR-215 — Gói Antigravity dựng lại được.** Bước 7 của `01-context-architect` trỏ tới
  `references/05-case-folder.md` (cách tìm thư mục ca) thay cho `commands/01-context.md`, vì
  Antigravity không có lệnh nên liên kết đó không chiếu được vào gói.

## [0.6.0] — 2026-12-16

- **SPR-212 — Station Contract v2.** `scripts/station_resolve.py` tìm gốc trạm và các ô dữ liệu
  từ `workspace.station.json`. Các lệnh viết và giao bản dùng ô theo tên, gồm `dev_cases`
  cho thư mục dự án thử. Cờ `--station`, bí danh `WRITING_STUDIO_DATA` và đường lùi
  `workspace/` của xưởng vẫn dùng được.

## [0.5.0] — 2026-12-04

Bản chuẩn hoá theo chuẩn repo v4 và hệ sinh thái OpcOS. Bài, ca viết và hợp đồng dữ liệu của 5 trục
không đổi; biến `WRITING_STUDIO_DATA` vẫn chạy (bí danh).

### Thêm

- **Trạm tìm theo 5 bậc** (`shared/scripts/station.py`, mọi script dùng chung): `--station` →
  `WS_AGENT_WRITING_STUDIO` → bí danh `WRITING_STUDIO_DATA` → `<OPCOS_WORKSPACES>/_STUDIOS/agent-writing-studio`
  → không có trạm (dùng `workspace/` của repo). `python studio.py doctor` in trạm lấy từ nguồn nào và
  `WARN` khi hai biến trỏ hai nơi khác nhau. Tài liệu viết đường là `<trạm>/…`.
- **Giao vào thư mục dự án:** `deliver-docx --out <thư mục dự án>` ghi `.docx` + sidecar vào đó và nối
  một dòng `DELIVERY` (tên file, `sha256`, ngày, mã phòng) vào `PROJECT.md` — chỉ nối thêm, giữ kiểu
  xuống dòng của file. Thư mục dự án = đã có `PROJECT.md`, nằm trong cây trạm chung, hoặc trong
  `<trạm>/_dev/`; thư mục riêng khác chỉ nhận docx + sidecar. Không `--out` → `<trạm>/out/`. Đích nằm trong repo hay trong trạm ngoài
  `out/`, `_dev/` → từ chối, mã thoát 2, không ghi gì; `PROJECT.md` không phải UTF-8 → từ chối trước khi ghi.
- `studio.py install` vào trạm trong `_STUDIOS/` dựng khung `INDEX.md` + `station.json` khi còn thiếu (không ghi đè).
- Hồ sơ cộng đồng GitHub: `.github/CONTRIBUTING.md`, hai mẫu issue; ảnh mạng xã hội 1280×640
  `docs/media/social-preview.png`; đầu README nói dùng để làm gì, cho ai, ba ví dụ và nút Cài · Dùng · Trang web;
  mục «Hệ sinh thái OpcOS» ở hai README; `ECOSYSTEM.md` theo chuẩn v4.

### Đổi

- **Cài và dùng gom về `GUIDE.md` / `GUIDE.vi.md`.** `hosts/` đã gộp vào GUIDE (mỗi host một mục) và
  **bị gỡ**: link cũ tới `hosts/…` (kể cả bản phát hành v0.4.2) không còn đích — mở `GUIDE.md#install`.
  `INSTALL.md`, `START-HERE.md` cũng **bị gỡ** — cài và bài đầu tiên chỉ còn ở GUIDE; prompt cài cũ trỏ
  `INSTALL.md` cần đổi sang `GUIDE.md#install`.
- **Gỡ `GEMINI.md`.** Antigravity đọc thẳng `AGENTS.md`; `.claude/CLAUDE.md` là con trỏ duy nhất còn lại.
- **Tài liệu chi tiết gom về `docs/`.** `docs/agent-writing-studio.md` đổi tên thành `docs/VISION.md`;
  `docs/README.md` gộp vào mục lục `docs/index.md` / `docs/index.vi.md`; bỏ các file `.gitkeep` rỗng.
- Dời thư mục: `samples/` → `docs/samples/`, test fixtures → `tests/fixtures/`, ảnh README `assets/` →
  `docs/media/`, trang web có bản ở `docs/` (Pages đổi nguồn sang `/docs` ở bước phát hành).
- `LICENSE` đúng khuôn MIT để GitHub nhận đúng giấy phép.
- `AGENTS.md`: bảng ranh giới theo `<trạm>` 5 bậc, dòng giao nêu `DELIVERY`, mục cài trỏ GUIDE.
- **Đổi mặc định:** máy có `OPCOS_WORKSPACES` mà không đặt biến trạm nào → ca mới vào
  `<OPCOS_WORKSPACES>/_STUDIOS/agent-writing-studio`, không còn vào `workspace/` của repo; ca cũ ở
  `workspace/` vẫn nằm đó và `doctor` báo `WARN` để bạn dời.
- `install` từ chối dựng lại thư mục cũ khi bí danh `WRITING_STUDIO_DATA` trỏ chỗ đã dời mà trạm
  trong cây chung có thật (tránh tách đôi dữ liệu); `doctor` chỉ cách đặt biến mới.
- `ECOSYSTEM.md`: bỏ tên repo skill cũ đã gộp; `studio.py` in lệnh cài `claude plugin marketplace add OPC-VN/<repo>` (owner GitHub mới).
- `CLAUDE.md` dời từ gốc sang `.claude/CLAUDE.md` (một dòng `@../AGENTS.md`): `claude plugin validate --strict` đỏ khi
  plugin có `CLAUDE.md` gốc («not loaded as project context»); `@import` tính đường từ file chứa nó, nên luật `AGENTS.md`
  nay được nạp thật khi mở repo trong Claude Code.
- Bảng lệnh cho người đọc dời từ `commands/README.md` sang `docs/commands.md`: mọi file trong `commands/` thành một lệnh,
  nên README cũ hiện thành lệnh rác `/agent-writing-studio:README` và làm `validate --strict` đỏ.

## [0.4.3] — 2026-10-28

### Thêm

- `01-context-architect`: hai chế độ đầu vào, «ý thô → angle» (chỗ tự suy ghi `inferred`) và «nâng post → blog».
- `shared/genres/blog.md`: mở rộng một dòng `anti_llm_defaults` (không hô «nóng» thay cho phân tích; bản gom ở `02-cowriter/references/04-anti-llm-patterns.md` đổi theo) và một vế ở
  `honesty` (bài chiến lược có cơ hội, rủi ro, khuyến nghị).
- Nguồn: tự viết (chủ repo).

## [0.4.2] — 2026-09-30

Bản vệ sinh repo. Hành vi chạy không đổi, trừ việc thêm `workspace/.gitignore` khi tạo workspace.
Không đổi hợp đồng dữ liệu, không đổi thứ tự phân giải đường dữ liệu.

### Sửa

- **Workspace tự mang `.gitignore`.** `./workspace` tính theo thư mục đang mở, nên mở một dự án riêng
  thì bài thật rơi vào `<dự án>/workspace/`, nơi `.gitignore` của repo này không với tới. Nay
  `extract.py` (khi thư mục ca nằm trong `./workspace`) và `studio.py install` (khi dựng `workspace/`
  mới) ghi `workspace/.gitignore` chứa `*` nếu file đó chưa có. Không bao giờ ghi đè file đã có;
  station `WRITING_STUDIO_DATA` và `--out` ngoài `workspace/` không bị đụng.
- `skills/README.md` bỏ câu dạy chép skill sang thư mục của host (trái `hosts/README.md`), thay bằng
  con trỏ tới `hosts/README.md`.
- `AGENTS.md`: ghi chú macOS cho lệnh `doctor` và lệnh chạy test (`python3.12`, hoặc Python của venv).

### Repo và CI

- Thêm `.gitattributes` (`* text=auto`, `*.docx binary`): xuống dòng trong Git không còn phụ thuộc
  `core.autocrlf` của máy commit. Không file nào trong index đổi xuống dòng.
- `.gitignore` chặn thêm rác hệ điều hành (`.DS_Store`, `._*`, `Thumbs.db`, `desktop.ini`), cấu hình
  riêng của máy (`/.claude/settings.local.json`, `/.idea/`, `/.vscode/`), `/venv/`, cache công cụ
  (`.mypy_cache/`, `.ruff_cache/`, `*.egg-info/`) và nháp tạm `/.tmp/`.
- CI: `actions/checkout` v4.2.2 → v5.1.0, `actions/setup-python` v5.6.0 → v6.3.0 (chạy Node 24), vẫn
  ghim theo SHA commit.

### Test

- `test_station_paths.py`: `extract.py` tạo workspace thì có `.gitignore`, chạy lại không đổi, file
  người dùng có sẵn không bị đè, `--out` ngoài workspace không sinh gì, Git thật bỏ qua bài trong đó.
- `test_studio_lifecycle.py`: `install` dựng workspace mới thì có `.gitignore`, workspace có sẵn thì
  không thêm gì.
- `test_install_docs.py` quét cả `skills/README.md`; `test_repo_gates.py` thêm ca cho các dòng
  `.gitignore` mới.

## [0.4.1] — 2026-09-30

Bản vá tài liệu cho macOS. Không đổi mã, không đổi hợp đồng dữ liệu, không đổi thứ tự phân giải đường
dữ liệu (`--station` → `WRITING_STUDIO_DATA` → `<repo>/workspace/`).

### Sửa

- `install/index.html` bỏ lời khuyên "macOS có thể là `python3`": trên Mac `python3` của hệ thống có
  thể là 3.9, quá cũ cho `studio.py` (cần 3.10+). Trang nay nói `python3.12`, giống `INSTALL.md`.
- Thêm ghi chú macOS `python3.12` ở những trang dạy `python studio.py` mà còn thiếu: `index.html`
  (cả dòng `pip install`), `START-HERE.md`, `hosts/README.md`, `hosts/{claude,codex,antigravity}/README.md`.
- `docs/ARCHITECTURE.md` bỏ số test ghi cứng đã trôi xa số thật.

### Test

- `test_docs_drift.py`: cổng "không ghi cứng số test" quét **mọi** `.md`/`.html` public (trừ
  CHANGELOG), không chỉ danh sách trang chỉ đường — danh sách cũ bỏ sót `docs/ARCHITECTURE.md`.
- `test_install_docs.py` (`MacPythonTests`): trang nào dạy `python studio.py` phải nói `python3.12`;
  `python3` trơn chỉ được nhắc để cảnh báo bản 3.9.

## [0.4.0] — 2026-09-29

### Breaking / cần làm khi nâng cấp

- **Workspace mặc định đổi tên `.work/` → `workspace/`** (giống các xưởng anh em: không đặt biến là
  dữ liệu ở `<repo>/workspace/`). Không có gì tự dời, không mất dữ liệu:
  - chỉ có `.work/` → xưởng **vẫn đọc nó** (script `extract.py` cũng vậy, kèm cảnh báo); `doctor` báo
    `data WARN`; `install` giữ nguyên, không tạo `workspace/` bên cạnh;
  - `python studio.py migrate` in kế hoạch (xem trước) · `migrate --yes` đổi tên thư mục một bước, ghi
    nhật ký `workspace/.studio-migrate.json` · `migrate --undo --yes` trả lại;
  - có **cả hai** thư mục → `doctor` báo `data FAIL`, `migrate` và `install` từ chối (mã 2) — không tự
    gộp; cách xử lý ở `docs/troubleshooting.md`;
  - `WRITING_STUDIO_DATA` vẫn thắng cả hai.
- **Bỏ tên biến kho tri thức cũ `OPCOS_BRAIN_PATH`** (đã báo trước ở 0.3.0). Chỉ còn
  `WRITING_STUDIO_KNOWLEDGE`; máy chỉ đặt tên cũ thì `doctor` báo `knowledge NOT_CHECKED` — đặt tên mới.
- Tài liệu cầu kho tri thức đổi tên: `skills/01-context-architect/references/03-knowledge-bridge.md`.
  Trường `brain_pointers[]` của `context.json` **giữ nguyên** (không đổi hợp đồng dữ liệu).
- `README.md` nay là bản **tiếng Anh**; bản tiếng Việt đầy đủ chuyển sang `README.vi.md`.

### Mới

- `studio.py migrate [--undo] [--yes]`.
- `GUIDE.md` / `GUIDE.vi.md`: một ca đi trọn năm trục. `docs/troubleshooting.md`: bảng lỗi (dời từ
  `INSTALL.md`), cách dời workspace, cách xử lý khi có cả hai thư mục, mã thoát.
- `NOTICE` + `provenance.json`: dữ liệu đi kèm (kho thành ngữ MIT, mã băm + commit nguồn đã ghim) và
  thư viện tuỳ chọn kèm giấy phép; test `tests/shared/test_provenance.py`.
- Test mới: `test_host_docs.py` (lệnh dạy trong tài liệu host có thật), `test_docs_drift.py` (phiên bản,
  lệnh, cặp ngôn ngữ, tên workspace), kiểm di trú trong `test_studio_lifecycle.py`.

### Ranh giới public

- `.gitignore` neo gốc `/workspace/`, `/.work/`, `/.venv/`; `.env*` (trừ `.env.example`); test đọc Git
  index canh thêm `workspace/`, `docs/plans/`, `docs/results/`.
- Bỏ tên riêng của kho tri thức cá nhân của tác giả và tên ca thật khỏi cây public (tài liệu, schema,
  lệnh, script, test) — thay bằng "kho tri thức" và ca ví dụ `ca-mau-01` / `ca-mau-02`.
- Cổng chống rò (`test_public_boundary.py`) đọc thêm **danh sách cấm riêng nằm ngoài repo** qua biến
  `WRITING_STUDIO_LEAK_DENYLIST`; không đặt biến thì bỏ qua kèm lời nhắn, báo lỗi không in lại cụm cấm.
- Trang giới thiệu bỏ con số test ghi cứng.
- Provenance giữ luật de-name (31/08/2026): sổ nguồn phương pháp nằm ngoài repo; ngoại lệ có tên nguồn
  duy nhất là notice MIT bắt buộc trong `skills/04-humanizer/assets/idioms.json` (ghi trong `NOTICE`).

### Tài liệu

- `AGENTS.md`: bảng ranh giới dùng `workspace/`; agent thấy `.work/` đầu phiên thì báo người dùng và chỉ
  chạy `migrate --yes` khi được đồng ý; nhắc đặt `WRITING_STUDIO_LEAK_DENYLIST` trước khi phát hành.
- `README.vi.md` mục 5: bảng chế độ trục 5 nói đúng cách chọn — thư mục ca có cả `draft.meta.json` lẫn
  `sentences.json` thì `05-audit` chạy `audit`, không có bản tự khai (hoặc `--blind`) thì `blind`.
  Hành vi không đổi.

### Cài đặt trên macOS

- `INSTALL.md`: gọi `python3.12` rõ ràng; kiểm biến môi trường bằng `zsh -lic`; đường plugin Claude Code
  cũng clone repo để chạy được `studio.py doctor` như prompt yêu cầu; đường Codex nói rõ mở thư mục nào.

## [0.3.0] — 2026-09-29

### Luật dẫn nguồn (trục 2 + trục 3)

- `02-cowriter`: **không gán nhận định cho nguồn** — "Theo X…" chỉ viết khi câu ấy có thật trong tư
  liệu đang cầm. Luật đầy đủ + ví dụ: `skills/02-cowriter/references/05-source-attribution.md`.
- `03-critique`: bước 4 **rà dẫn nguồn**, bắt buộc, không phụ thuộc `lenses[]`; `critique.json` phải
  nói ra kết quả rà, im lặng không tính là đã rà. Chi tiết: `skills/03-critique/references/06-source-check.md`.

### Biến kho tri thức đổi tên: `WRITING_STUDIO_KNOWLEDGE`

Gốc kho tri thức cá nhân (bậc 1 khi phân giải `writer_profile_ref`, `brain_pointers[]`) nay đọc từ
`WRITING_STUDIO_KNOWLEDGE`. Tên cũ `OPCOS_BRAIN_PATH` vẫn được đọc làm **đường lùi** khi tên mới chưa
đặt, và sẽ bỏ ở 0.4. **Không còn mặc định đoán một thư mục kho tri thức trong home**: không đặt biến nào là không có kho tri thức
— studio vẫn chạy, bài mang giọng mặc định của thể loại.

### Cài đặt: không còn chép `skills/` bằng tay

- README và trang giới thiệu bỏ hướng dẫn `cp -r skills/*` / `Copy-Item`. Đường cài: plugin Claude Code
  (`claude plugin marketplace add` + `install`), hoặc clone rồi mở thẳng thư mục repo (Codex, Antigravity).
- Mới: `AGENTS.md` (hướng dẫn chuẩn cho mọi agent; `CLAUDE.md`, `GEMINI.md` là con trỏ), `INSTALL.md`
  cho agent kèm prompt dán tiếng Việt/tiếng Anh, `START-HERE.md`, `hosts/` theo từng ứng dụng, trang
  `/install/`.
- Mới: `studio.py doctor · install · update · uninstall` (Python 3.10+, chỉ thư viện chuẩn). `install` chỉ
  dựng thư mục dữ liệu và **in** lệnh đăng ký host; `uninstall` không xoá dữ liệu.
- Mới: `samples/` — một ca mẫu tự soạn kèm `critique.json` kỳ vọng; `doctor` kiểm offline.

### Workspace mặc định `.work/`

Không đặt `WRITING_STUDIO_DATA` thì `.work/` trong thư mục đang mở là **workspace mặc định** (Git bỏ
qua), không còn là "lưới an toàn". Station riêng vẫn dùng như cũ, nay là tuỳ chọn; tài liệu có lệnh cho
cả Windows (`setx`) và macOS (`export`).

### Hạ tầng

- CI `.github/workflows/tests.yml`: Windows + macOS, Python 3.10 · 3.12 · 3.13, mọi nhánh, cả hai runner.
- `.codex-plugin/plugin.json` cho Codex; test khoá một số phiên bản ở bốn chỗ khai.
- `.gitignore` chặn file bí mật (`.env*` trừ `.env.example`, khoá, credential); test đọc Git index.
- Test chạy xanh trên máy chỉ có `requirements-dev.txt` (thiếu `underthesea`, `python-docx` thì tự bỏ
  qua kèm lý do).

## [0.2.1] — 2026-09-14

### Hợp đồng `writer_profile_ref` / `profile_used`: ba gốc, không phá vỡ tương thích

Hai trường là đường **tương đối**, agent tự ghép theo thứ tự: (1) gốc kho tri thức cá nhân
`OPCOS_BRAIN_PATH` → (2) gốc station `WRITING_STUDIO_DATA` → (3) gốc repo. Chuỗi không chứa `/` là slug
(`writers/<slug>/profile.yaml` ở station, rồi `shared/writers/<slug>/` trong repo). Giá trị cũ dạng
`writers/<slug>/profile.yaml` hay slug trần vẫn hợp lệ và phân giải như trước. Mô tả cập nhật ở
`context.schema.json`, `draft.schema.json`, lệnh `01-context`, `04-humanize` và cầu kho tri thức.

### `profile_build.py` 1.1

- Bỏ frontmatter YAML ở **đầu** file `.md`/`.txt` trước khi đo — trỏ `--samples-dir` thẳng vào thư mục
  bài mẫu trong kho tri thức mà mã băm, số đo không đổi. Vạch `---` giữa thân bài không bị đụng.
- Cờ mới `--keep-manual [PATH]`: dựng lại hồ sơ mà giữ phần điền tay (`voice_notes`,
  `ownership_confirmed_by`, `known_typos`, `pet_templates` thêm tay, thuật ngữ, dòng `limitations` viết
  tay). Thiếu hồ sơ cũ: vẫn ghi, thoát mã 1. Chỉ in số lượng đã giữ.
- `voice_notes` nhiều dòng xuất dạng khối YAML `|` để còn sửa tay được.

### Tài liệu

- README §8.2 sửa trạng thái hồ sơ giọng của chủ repo: đã `ready` từ 5 bài chính chủ.
- README, `shared/writers/README.md`, `docs/ARCHITECTURE.md`, `docs/SCORING.md`, trang giới thiệu: station
  giữ ca chạy và sản phẩm; hồ sơ giọng, bài mẫu, chân dung độc giả nên nằm trong kho tri thức.

## [0.2.0] — 2026-09-13 · ĐỔI TÊN, CÓ PHÁ VỠ TƯƠNG THÍCH

### Phá vỡ tương thích: bảy lệnh đổi tên

Tên lệnh cũ **không còn**. Ai đã cài bản 0.1.x phải cập nhật plugin rồi dùng tên mới.

| Lệnh cũ | Lệnh mới |
|---|---|
| `/agent-writing-studio:01-boi-canh` | `/agent-writing-studio:01-context` |
| `/agent-writing-studio:02-viet-nhap` | `/agent-writing-studio:02-draft` |
| `/agent-writing-studio:03-phan-bien` | `/agent-writing-studio:03-critique` |
| `/agent-writing-studio:04-bien-tap` | `/agent-writing-studio:04-humanize` |
| `/agent-writing-studio:05-giam-dinh` | `/agent-writing-studio:05-audit` |
| `/agent-writing-studio:giao-docx` | `/agent-writing-studio:deliver-docx` |
| `/agent-writing-studio:danh-sach` | `/agent-writing-studio:list` |

Không giữ lệnh cũ làm bí danh: hợp đồng test khoá đúng bảy file trong `commands/`, và hai lệnh
cùng trỏ một chỗ sẽ làm lệnh liệt kê in đôi.

### Bốn hồ sơ thể loại Việt đổi slug

| Slug cũ | Slug mới | Tên tiếng Việt giữ nguyên trong bài |
|---|---|---|
| `chinh-luan` | `commentary` | chính luận |
| `de-cuong-nghien-cuu` | `thesis-proposal` | đề cương nghiên cứu sinh |
| `bao-cao-thuc-tap` | `internship-report` | báo cáo thực tập |
| `sang-kien-kinh-nghiem` | `teaching-initiative` | sáng kiến kinh nghiệm |

Mỗi hồ sơ có thêm một dòng khai slug và tên tiếng Việt ngay dưới tiêu đề, để agent khớp được khi
người dùng gọi tên Việt.

### Tên file và tài liệu

- `docs/KIEN-TRUC.md` thành `docs/ARCHITECTURE.md`; `docs/CHAM-DIEM.md` thành `docs/SCORING.md`.
- `shared/scripts/xuat_docx.py` thành `shared/scripts/export_docx.py`.
- `skills/04-humanizer/assets/thanh-ngu.json` thành `assets/idioms.json` (notice MIT giữ nguyên).
- Hai mươi lăm file trong `references/` của năm skill đổi sang tên tiếng Anh. Nội dung vẫn tiếng Việt.

### Cố ý KHÔNG đổi

Mọi `id` trong YAML và JSON — `hook_giai_quyet_cta`, `chat_lieu_rieng`, `luan_de_phan_de`,
`audience_fields`, `pet_templates[].id`, tên họ tell. Đó là **hợp đồng dữ liệu máy đọc**, có trong
hồ sơ giọng và file kết quả của những ca đã chạy; đổi chúng là làm hỏng dữ liệu cũ mà không ai được
lợi. Nội dung tiếng Việt của tài liệu cũng giữ nguyên, đúng luật "frontmatter tiếng Anh, thân bài
tiếng Việt".

### Thêm

- Hàng rào de-name nay chặn cả **tên riêng của chủ repo**, không chỉ tên repo nguồn. Slug ví dụ
  trong tài liệu và test là `writer-a`.
- `README` nói rõ **ba tầng**: repo giữ luật chung, kho tri thức cá nhân giữ giọng riêng, station giữ
  số đo và sản phẩm.

## [0.1.2] — 2026-08-31

README cho mọi thư mục gốc, lệnh đánh số theo trục, tài liệu kế hoạch và kết quả chuyển thành nội
bộ, banner, mục giấy phép và trích dẫn rõ trong README.

## [0.1.1] — 2026-08-31

Gộp bốn sub-skill giám định vào cây năm trục, thêm bảy lệnh chạy lẻ, script xuất `.docx`.

## [0.1.0] — 2026-08-31

Bản công khai đầu tiên: năm trục, chín hồ sơ thể loại, station tách khỏi repo, khử tên nguồn.
