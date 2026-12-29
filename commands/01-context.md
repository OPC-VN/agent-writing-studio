---
description: Axis 1 — interview the user until the brief is real, then write context.json for the case folder
argument-hint: [đề bài, hoặc slug ca đang làm]
---

Người dùng muốn dựng **bối cảnh** (trục Y1) cho: **$ARGUMENTS**

## Nạp trước khi làm

Chốt `writing_mode`, cách xưng và quyết định cần xin theo `references/06-authorship.md` của trục 1.

Đọc `skills/01-context-architect/SKILL.md` của repo agent-writing-studio
(cài dạng plugin thì là `${CLAUDE_PLUGIN_ROOT}/skills/01-context-architect/SKILL.md`), rồi làm theo
đúng trình tự trong đó. Hồ sơ thể loại nằm ở `shared/genres/<slug>.md` — đọc **mục §1** của đúng
thể loại người dùng nói; chưa biết thể loại thì hỏi, đừng đoán.

## Thư mục ca

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work --ensure` và thêm `<slug>/`
vào đường trả về. Chế độ mặc định của xưởng dùng `./workspaces/<slug>/`. Chưa có slug thì đề xuất
một slug kebab-case từ đề bài và xác nhận với người dùng trước khi tạo thư mục.

## Đầu vào

Khi gọi lại một ca, đọc [luật xử lý phiếu](../shared/references/review-followup.md).

Lệnh này là **bước đầu chuỗi**. Chưa có hồ sơ thì dựng mới. Ca đã có `context.json` theo luật xử lý
phiếu ở trên.

Tuỳ chọn có thì tốt: hồ sơ giọng người viết — trong kho tri thức cá nhân (`WRITING_STUDIO_KNOWLEDGE`) hoặc
ô `writers` từ `python "<gốc_plugin>/scripts/station_resolve.py" slot writers`, tại `<slug>/profile.yaml`; dựng bằng
`python "<gốc_plugin>/shared/scripts/profile_build.py" --writer <slug> --samples-dir <thư mục bài mẫu> --out <đường profile>` (cần ≥3 bài chính chủ). Thứ tự tra đủ ba gốc: xem [cầu kho tri thức](../skills/01-context-architect/references/03-knowledge-bridge.md).

## Đầu ra

`<thư-mục-ca>/context.json` theo `shared/schemas/context.schema.json`.

## Chỉ làm đúng bước này

Xong `context.json` thì **dừng**. Không tự dựng dàn ý, không tự viết nháp — đó là
`/agent-writing-studio:02-draft`, và cổng cứng của trục 1 là *chưa gỡ hết điều kiện thì dừng*,
không phải *cứ viết rồi tính*. Hỏi mục chưa hỏi, theo luật phỏng vấn. Cuối lượt in đường dẫn tuyệt đối của `context.json`. Chỉ nêu
câu lệnh chạy bước kế tiếp khi đủ điều kiện theo hướng dẫn trên.

## Tóm tắt cho `/agent-writing-studio:list`

- **Trục:** Y1 · Bối cảnh
- **Làm gì:** phỏng vấn ý đồ, luận đề, độc giả, ràng buộc, bằng chứng đang có
- **Cần đầu vào:** không (bước đầu chuỗi)
- **Ra file:** `context.json`
