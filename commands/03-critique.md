---
description: "Use when a draft needs scoring or critique before editing: axis 3 scores each criterion against the genre rubric with quotable evidence and no total score. Not for grading learner projects, reviewing a research paper, or detecting AI writing."
argument-hint: [slug ca, hoặc đường dẫn file cần chấm]
---

Người dùng muốn **phản biện** (trục Y3): **$ARGUMENTS**

## Nạp trước khi làm

Đối chiếu từng nhận định. Bản giao cần `critique.json` có `summary` và `source_sha256` trên đúng nội dung đã đọc.

Đọc `skills/03-critique/SKILL.md` của repo agent-writing-studio
(dạng plugin: `${CLAUDE_PLUGIN_ROOT}/skills/03-critique/SKILL.md`). Barem của thể loại nằm ở
**mục §3** của `shared/genres/<thể-loại>.md`.

## Đầu vào

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work` và thêm `<slug>/`
vào đường trả về. Chế độ mặc định của xưởng dùng `./workspaces/<slug>/`.

Trước khi đọc bài, lấy thể loại, đề bài, barem và tư liệu nguồn từ lời người dùng; thiếu thì hỏi một lượt, nói rõ là
không tự lấy từ `context.json`. Người dùng nói không có barem thì dùng §3.

Từ thư mục ca:

- Tệp người dùng chỉ định, kể cả bản cuối. Chỉ mặc định `draft.md` khi người dùng gọi theo slug và
  không chọn tệp khác.
- `sentences.json` của đúng bản cần chấm — **bắt buộc** để neo mọi nhận xét vào `sentence_id`;
- `context.json` — nên có, nhưng **chỉ mở ở bước «mở phong bì»**, sau khi chấm xong (trừ hồ sơ khai `blind_referee: false`);
  barem thật của nhiệm vụ thì nhận riêng (`rubric_source`).
- `draft.meta.json` — cũng **chỉ mở sau khi chấm xong**. Đọc từng tệp theo tên, không in gộp cả thư mục ca.

Thiếu tệp được chỉ định thì báo đúng đường dẫn tệp đó và dừng. Chỉ báo thiếu `draft.md` khi cần
bản mặc định mà không có tệp này. Kèm lệnh sinh ra nó (`/agent-writing-studio:02-draft <slug>`).

Về bản thảo và chỉ mục câu, trước khi khóa điểm chỉ mở bản được chọn để chấm và chỉ mục của chính bản đó. Theo
[cách lấy và bàn giao chỉ mục của đúng bản](../shared/references/sentence-index.md).

Không nhận được barem thật thì vẫn chấm theo §3 và ghi vào `limitations[]`. Mở phong bì mới thấy barem thì không
đổi điểm; ghi hạn chế và báo người dùng chấm lại với barem đó ở phiên mới.

## Đầu ra

`<thư-mục-ca>/critique.json` theo `shared/schemas/critique.schema.json`. **Không có điểm tổng** —
điểm tổng che mất chỗ yếu. Mỗi nhận xét phải có `sentence_id`, câu trích và việc phải sửa.

Khi chấm lại, theo [cách lưu phiếu cũ và phiếu mới](../shared/references/review-followup.md#lưu-phiếu-khi-kiểm-lại).

Đưa kết quả chấm cho ai, dưới dạng nào, cũng kèm nguyên `limitations[]`; `blind_referee: false` thì nói rõ.
Chép nguyên văn từng mục trong `limitations[]` từ phiếu đã khóa. So từng mục với phiếu trước khi trả.

## Chỉ làm đúng bước này

Chấm xong thì dừng. **Không tự sửa bài** — sửa là việc của `/agent-writing-studio:04-humanize`, và trục
4 không được xem điểm trục 5 của chính bài đang sửa.

## Tóm tắt cho `/agent-writing-studio:list`

- **Trục:** Y3 · Phản biện
- **Làm gì:** chấm từng tiêu chí theo barem thể loại, soi ngụy biện, xếp việc phải sửa
- **Cần đầu vào:** tệp cần chấm + `sentences.json` của tệp đó (nên có `context.json`)
- **Ra file:** `critique.json`
