---
description: Axis 4 — edit prose toward the author own voice in one of three output modes, never touching facts
argument-hint: [slug ca hoặc đường dẫn file; thêm "dán-text" nếu dán thẳng văn bản]
---

Người dùng muốn **biên tập** (trục Y4): **$ARGUMENTS**

## Nạp trước khi làm

Đọc `skills/04-humanizer/SKILL.md` của repo agent-writing-studio
(dạng plugin: `${CLAUDE_PLUGIN_ROOT}/skills/04-humanizer/SKILL.md`), và **chọn chế độ đầu ra trước
khi sửa chữ nào** theo `skills/04-humanizer/references/06-output-modes.md`:

- người dùng dán văn bản vào lượt → *dán-text*;
- người dùng đưa đường dẫn file → *file*;
- lệnh này được một quy trình lớn hơn gọi vào → *nhúng-trong-task*.

Quy tắc biên tập của thể loại nằm ở **mục §4** của `shared/genres/<thể-loại>.md`.
Tự soát chữ theo [hướng dẫn chọn chuẩn](../shared/references/vi-text-format.md).

## Đầu vào

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work` và thêm `<slug>/`
vào đường trả về. Chế độ mặc định của xưởng dùng `./workspaces/<slug>/`. Liệt kê thư mục ca trước khi sửa;
phiên khác có thể vừa ghi `critique.json` vào đó.

Khi gọi lại một ca, đọc [luật xử lý phiếu](../shared/references/review-followup.md).

Từ thư mục ca:

- văn bản cần sửa — `draft.md`, hoặc file người dùng chỉ định, hoặc đoạn dán thẳng;
- `sentences.json` của bản trước khi sửa để neo từng nhát vào `sentence_id`. Theo
  [cách lấy chỉ mục của đúng bản](../shared/references/sentence-index.md).
- `critique.json` nên có. Nhận việc `must_fix[]` theo luật xử lý phiếu ở trên.
- `draft.meta.json` — **ranh giới đạo đức**: trục 4 chỉ chạy trên bản thảo đã biết nguồn gốc. Trường
  `profile_used` khác `null` thì nạp hồ sơ giọng theo luật phân giải của
  [cầu kho tri thức](../skills/01-context-architect/references/03-knowledge-bridge.md): đường tương đối → kho
  tri thức (`WRITING_STUDIO_KNOWLEDGE`) → station → repo; slug → `<slug>/profile.yaml` trong ô `writers` từ
  `python "<gốc_plugin>/scripts/station_resolve.py" slot writers`,
  fallback `shared/writers/<slug>/`. Đó là hồ sơ giọng của chính tác giả, và `voice_priority` của hồ sơ thể loại cho nó thắng mặc định.

Thiếu văn bản thì dừng và nói rõ. Thiếu `critique.json` thì vẫn sửa được, nhưng nói rõ đang sửa mà
chưa có danh sách việc phải sửa của trục 3 (`/agent-writing-studio:03-critique <slug>`). Thiếu
`draft.meta.json` mà bài đến từ ngoài studio: vẫn sửa được, nhưng không phát `polished.provenance.json`,
cả dạng file lẫn chú thích cuối bài; không bịa mã băm hay tỷ lệ. Ghi vào `warnings[]` của
`polish.diff.json` câu «Bài không có `draft.meta.json`: không có bản tự khai đi kèm; bài đã qua biên tập
máy.» và nói lại câu đó cho người dùng. Đề nghị người dùng báo lại điều này cho người nhận. Trục 4 **không phải dịch vụ né máy chấm AI**.

## Cổng fail-closed

Phát hiện mình đã thêm hoặc bớt một dữ kiện (`facts_added` / `facts_removed` khác rỗng) →
**trả lại bản gốc**, không sửa tiếp, và báo lỗi.

## Đầu ra

- `<thư-mục-ca>/polished.md`
- `<thư-mục-ca>/polish.diff.json` — từng nhát sửa: vị trí, lý do, trước/sau
- `polished.provenance.json` (chỉ khi có `draft.meta.json`) lưu trong ca để dùng khi giao đủ hồ sơ. `inventory` ghi vào `review-manifest.json`; `sentence_id`, `meaning` ghi vào `polish.diff.json`. Nếu chọn `author-only`, không chạy sửa văn bản.

Ghi `polish.diff.json` và, khi có `draft.meta.json`, bản tự khai trước, rồi chạy `python "<gốc_plugin>/skills/04-humanizer/scripts/polish_check.py" --before <bản gốc> --after <bản sửa> --genre <slug> --diff <ca>/polish.diff.json`. Mã 2: trả bản gốc. Mã 1: nêu mọi cảnh báo cho người dùng.

## Chỉ làm đúng bước này

Không tự giám định, không tự xuất docx. Giao thành phẩm là `/agent-writing-studio:deliver-docx`
— bước xuất bản đó nhận `--out <thư mục dự án>` (Word, hồ sơ nếu đủ điều kiện kèm theo và dòng `DELIVERY` trong
`PROJECT.md`); không có `--out` thì vào ô `exports` của trạm (`workspaces/out/` ở chế độ mặc định). Không bao giờ ghi bản giao ra chỗ khác.

## Tóm tắt cho `/agent-writing-studio:list`

- **Trục:** Y4 · Biên tập
- **Làm gì:** sửa về phía giọng tác giả, có vùng cấm sửa; 3 chế độ đầu ra
- **Cần đầu vào:** `draft.md` + `sentences.json` (nên có `critique.json`, `draft.meta.json`)
- **Ra file:** `polished.md` · `polish.diff.json` · `polished.provenance.json` (chỉ khi có `draft.meta.json`)

Với `administrative` cần giao có khung, khi bản đã sẵn sàng cho người đọc kiểm bản cuối thì chuyển
sang [bước soạn khung trước khi khóa phiếu đọc](../skills/05-forensics/references/06-final-reading.md#soạn-khung-trước-khi-khóa-phiếu-đọc).
