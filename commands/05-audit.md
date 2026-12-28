---
description: Axis 5 — forensic review for AI-written passages; audit mode when both draft.meta.json and sentences.json exist, otherwise blind
argument-hint: [slug ca hoặc đường dẫn tài liệu; thêm --blind để chấm mù]
---

Người dùng muốn **giám định** (trục Y5): **$ARGUMENTS**

## Nạp trước khi làm

Đọc router `skills/05-forensics/SKILL.md`
(dạng plugin: `${CLAUDE_PLUGIN_ROOT}/skills/05-forensics/SKILL.md`), rồi gọi **ba skill con nằm ngay
trong thư mục đó**, đúng thứ tự:

1. `skills/05-forensics/05a-reading/SKILL.md` — đọc mù, gán nhãn câu, lập findings;
2. `skills/05-forensics/05b-scoring/SKILL.md` — tính S/C sau khi bản đọc đã khoá;
3. `skills/05-forensics/05c-reporting/SKILL.md` — báo cáo, phản chứng, câu hỏi xác minh.

Chuẩn mực thể loại nằm ở **mục §5** của `shared/genres/<thể-loại>.md`.
Khi đối chiếu cách trình bày, xem [hướng dẫn chọn chuẩn chữ](../shared/references/vi-text-format.md).

## Chọn chế độ — chọn sai là đọc sai kết quả

- **`audit`** — bật khi thư mục ca có **cả** `draft.meta.json` lẫn `sentences.json`. Chỉ mở
  `draft.meta.json` **sau** khi bản đọc mù đã khoá, đối chiếu với bản tự khai và **báo câu chưa khai** (không suy ra máy viết).
  Phần đối chiếu ID chạy bằng `python "<gốc_plugin>/shared/scripts/check_spans.py" --meta <ca>/draft.meta.json --text <ca>/draft.md --sentences <ca>/sentences.json`, 0 gọi mô hình.
  Báo cáo nêu từng lệnh `check_spans.py` đã chạy và mã thoát thật của nó; lệnh chưa chạy thì ghi là chưa chạy. Mã khác 0 mà không in bảng đối chiếu là lệnh hỏng, không phải bản khai lệch.
  Bản tự khai thuộc `draft.md`. Văn bản đọc là `polished.md` (index đã sinh lại từ nó) thì sau khi khoá bản đọc mù chạy
  `python "<gốc_plugin>/shared/scripts/check_spans.py" --meta <ca>/draft.meta.json --text <ca>/draft.md --out <ca>/doi-chieu.json`, **không** kèm `--sentences`.
  Nối câu của `polished.md` về **câu của `draft.md`**: trùng nguyên văn, hoặc qua `after` → `before`
  trong `polish.diff.json`; không theo mã câu. Câu tách nối về cùng câu gốc, câu gộp nối về mọi câu góp phần.
  Rồi tra câu đó trong kết quả `check_spans.py`: nằm trong danh sách
  chưa khai thì ghi «chưa khai»; câu gộp có một phần chưa khai cũng ghi «chưa khai». Chỉ câu không nối được về
  `draft.md` mới ghi «chưa đối chiếu được», **không** gọi là câu chưa khai hay câu máy viết, và ghi kèm
  «sổ sửa có thể thiếu». Báo cáo nêu số câu và liệt kê từng câu của cả hai loại; còn câu chưa đối chiếu thì
  không kết luận «khớp». Mã 0 không có nghĩa là không có câu chưa khai, phải đọc danh sách (`undeclared` trong
  `doi-chieu.json`). Câu chưa khai: `co-writing`, `author-only`: bản tự khai coi câu đó do người viết,
  liệt kê trung tính. `ai-drafting`: ghi «có thể khai thiếu, cần tác giả xác nhận», không kết luận «khớp». Không ghi
  `writing_mode`: xem `context.json`; vẫn không có thì ghi «chưa rõ cách viết, cần hỏi tác giả», không kết luận «khớp».
  Cả ba đều không suy ra máy viết. Kết quả là
  **báo cáo liêm chính, không phải điểm**.
- **`blind`** — mọi trường hợp còn lại (tài liệu từ ngoài không có bản tự khai), hoặc khi người dùng gõ `--blind`.
  Dùng cho hiệu chuẩn và đối chứng độc lập.

Thiếu `sentences.json` thì sinh lại **trước khi** chọn chế độ. Có bản tự khai mà vẫn chạy `blind` thì báo cáo ghi rõ «chưa đối chiếu bản tự khai» và lý do.

Báo cáo phải nói rõ: trên văn của studio, `low_signal` mù là **kết quả kỳ vọng, không phải bằng chứng**.

## Đầu vào

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work` và thêm `<slug>/`
vào đường trả về. Không có trạm thì dùng `./workspaces/<slug>/`. Cần đọc: văn bản (`polished.md`
hoặc `draft.md`, hoặc file người dùng đưa), `sentences.json`, và — cho chế độ `audit` —
`draft.meta.json`.

Thiếu `sentences.json`, hoặc văn bản cần đọc khác bản đã sinh ra nó (như `polished.md` sau trục 4): sinh lại bằng `python "<gốc_plugin>/skills/05-forensics/scripts/extract.py" <file> --out <ca>`
rồi nói rõ đã sinh. Thiếu `draft.meta.json`: **không chạy `audit`**, nói rõ đang chạy `blind` vì
không có bản tự khai (bài của studio thì `/agent-writing-studio:02-draft` là chỗ sinh ra nó), và
đừng đọc điểm mù thành phán xét.

## Đầu ra

Với bản chuẩn bị giao, chấm lại ở phiên mới và khóa phiếu đọc độc lập theo [hướng dẫn đọc bản cuối](../skills/05-forensics/references/06-final-reading.md) trước bước 05. `critique.json` và `reading.json` ghi mã nội dung của đúng bản cuối. Bước 05 ghi nhãn câu vào `forensic-reading.json` và không ghi đè `reading.json`.
Nếu bản giao cần khung hành chính, xem [bước soạn khung trước khi khóa phiếu đọc](../skills/05-forensics/references/06-final-reading.md#soạn-khung-trước-khi-khóa-phiếu-đọc). Nên giám định ở phiên khác phiên viết bài.

`<thư-mục-ca>/evidence.json` (theo `skills/05-forensics/assets/result.schema.json`) và `report.md`.
Mọi finding phải có vị trí, trích dẫn, **phản chứng** và cách kiểm tra. Không đầu ra nào đủ để kỷ
luật một người.

## Chỉ làm đúng bước này

Không tự sửa bài sau khi giám định. Hiệu chuẩn ngưỡng và dựng corpus là
`skills/05-forensics/05d-calibration/SKILL.md`, không gọi trong lượt review thường.

## Tóm tắt cho `/agent-writing-studio:list`

- **Trục:** Y5 · Giám định
- **Làm gì:** đọc mù → S/C → báo cáo; `audit` khi có cả `draft.meta.json` và `sentences.json`, còn lại `blind`; `--blind` ép chạy mù
- **Cần đầu vào:** văn bản + `sentences.json` (thêm `draft.meta.json` cho `audit`)
- **Ra file:** `evidence.json` · `report.md`
