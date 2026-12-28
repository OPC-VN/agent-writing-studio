# `shared/` — dữ liệu dùng chung của năm trục

Năm skill ở `skills/` là **cách làm**. Thư mục này là **thứ chúng đọc**. Tách ra vì nhiều trục cùng
cần một nguồn: kỳ vọng thể loại của người chấm (trục 3) và của người giám định (trục 5) mà nằm ở hai
chỗ thì chúng sẽ trôi xa nhau, mỗi nơi một kiểu.

| Thư mục | Là gì |
|---|---|
| `genres/` | **Hồ sơ thể loại** — 10 file, mỗi thể loại một file, mỗi hồ sơ đầy đủ đúng năm mục đánh số. Trục *N* đọc mục §*N*. Hồ sơ một phần (`commentary`, `internship-report`, `teaching-initiative`, `thesis-proposal`) chỉ có §5; trục 1–4 theo khoá `write_with` của nó. Đây là nơi bạn sửa khi muốn đổi cách chấm hay cách viết một thể loại. |
| `rules/` | **Danh mục tín hiệu** dạng máy đọc được: 33 dấu hiệu tiếng Việt (mỗi dấu hiệu kèm ví dụ **và** một câu người hoàn toàn hợp lệ chứa đúng dấu hiệu đó), cùng bảng chấm điểm. |
| `references/` | **Hướng dẫn dùng chung** — hiện có [cách chọn chuẩn chữ](references/vi-text-format.md): loại bài nào theo chuẩn nào, ai bắt buộc, viết hoa, số và ngày. |
| `schemas/` | **Hợp đồng hình dạng file** cho bối cảnh, bản nháp, phản biện, nhật ký biên tập và bản tự khai nguồn gốc. [`review-manifest.schema.json`](schemas/review-manifest.schema.json) quy định hồ sơ giao có kiểm. [`layout-data.schema.json`](schemas/layout-data.schema.json) quy định dữ liệu khung văn bản hành chính. |
| `scripts/` | **Lớp kiểm chứng** — script Python đo và đối chiếu: câu tự khai có khớp văn bản không, bản sửa có chạm vùng cấm không, xuất bản giao ra `.docx`. |
| `writers/` | Chỗ **khai hồ sơ giọng** người viết: chỉ có schema và hướng dẫn. |

## Hai điều dễ hiểu nhầm

**Script không phải bộ não.** Agent vẫn đọc, vẫn chấm, vẫn báo cáo được khi không cài thư viện Python
nào — script chỉ là lớp kiểm chứng đứng sau, để những gì agent nói còn có chỗ đối chiếu bằng máy.

**`writers/` không chứa người thật.** Hồ sơ giọng, bài mẫu, các ca chạy, corpus hiệu chuẩn — tất cả
nằm ngoài Git: kho tri thức cá nhân (`WRITING_STUDIO_KNOWLEDGE`), station riêng (`WS_AGENT_WRITING_STUDIO`, bí danh `WRITING_STUDIO_DATA`),
hoặc `workspaces/` bị Git bỏ qua. Trong repo chỉ có
`writer.schema.json`, `audience.schema.json` và [hướng dẫn khai hồ sơ](writers/README.md). Đó là quy
tắc cứng: dữ liệu định danh cá nhân không đi vào git.

Muốn soạn một hồ sơ thể loại mới: [`docs/GENRES.md`](../docs/GENRES.md).
Muốn hiểu ai đọc dữ liệu của ai: [`docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md).
