---
description: Axis 2 — build an outline to the depth the genre asks for, wait for approval, then draft prose with a machine-written self-declaration
argument-hint: [slug ca, hoặc đường dẫn thư mục ca]
---

Người dùng muốn **viết nháp** (trục Y2) cho ca: **$ARGUMENTS**

## Nạp trước khi làm

Kiểm tra `writing_mode` trước khi viết. `author-only` chỉ nhận góp ý riêng. Giữ tham chiếu dàn ý đã duyệt.

Đọc `skills/02-cowriter/SKILL.md` của repo agent-writing-studio
(dạng plugin: `${CLAUDE_PLUGIN_ROOT}/skills/02-cowriter/SKILL.md`) và làm theo đúng trình tự.
Khung viết của thể loại nằm ở **mục §2** của `shared/genres/<thể-loại>.md`.

## Đầu vào bắt buộc

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work` và thêm `<slug>/`
vào đường trả về. Chế độ mặc định của xưởng dùng `./workspaces/<slug>/`.

Khi gọi lại một ca, đọc [luật xử lý phiếu](../shared/references/review-followup.md).

Từ thư mục ca:

- `context.json` — đề bài, luận đề, độc giả, thể loại, ràng buộc.

**Thiếu file này thì DỪNG.** Nói đúng một câu: *"chưa có `context.json` trong `<đường dẫn>`; chạy
`/agent-writing-studio:01-context <đề bài>` để dựng trước"*. **Không** tự phỏng vấn thay trục 1, không
tự bịa bối cảnh để viết cho xong — một bản nháp dựng trên bối cảnh tự đoán là bản nháp phải bỏ.

## Cổng cứng giữa lệnh

Trước khi trình dàn ý, theo [cổng duyệt](../skills/02-cowriter/references/01-three-layer-outline.md#3-cổng-duyệt)
để xử lý các trường độc giả chưa xác nhận.

Dàn ý theo số tầng của thể loại (`outline_depth`) phải được **người dùng duyệt** rồi mới viết văn xuôi. Đây là cổng của chính trục 2,
không phải nghi thức: trình dàn ý, chờ trả lời, rồi mới viết.
Khi được duyệt, đổi trạng thái trong `outline.md` thành đã duyệt trước khi viết.

## Đầu ra

- `<thư-mục-ca>/draft.md`
- `<thư-mục-ca>/draft.meta.json` — bản tự khai câu nào do máy viết, theo
  `shared/schemas/draft.schema.json`
- `<thư-mục-ca>/sentences.json` — hệ đánh số câu dùng chung cho cả chuỗi

`sentences.json` sinh ở đây từ `draft.md` cuối và **sinh lại mỗi khi `draft.md` đổi**. Các trục sau đọc lại, **không trục nào được tự đếm câu**.

## Chỉ làm đúng bước này

Xong bản nháp thì dừng. Không tự chấm, không tự biên tập — đó là `03-critique` và `04-humanize`.
Chỉ báo đi tiếp khi đủ điều kiện theo hướng dẫn trên.
Khi báo xong, nhắc người dùng đưa thể loại, đề bài, barem và tư liệu nguồn lúc gọi bước 3, và gọi bước 3 ở phiên mới
vì phiên đã viết bài thì không chấm mù được.

## Tóm tắt cho `/agent-writing-studio:list`

- **Trục:** Y2 · Đồng viết
- **Làm gì:** dàn ý theo số tầng của thể loại (`outline_depth`) → chờ duyệt → viết văn xuôi + tự khai phần máy viết
- **Cần đầu vào:** `context.json` (từ `/agent-writing-studio:01-context`)
- **Ra file:** `draft.md` · `draft.meta.json` · `sentences.json`
