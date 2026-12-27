# ECOSYSTEM — agent-writing-studio

**Vai:** studio viết và biên tập chữ tiếng Việt của hệ sinh thái **OpcOS** — năm trục (bối cảnh, viết
nháp, phản biện, biên tập, giám định) và bàn giao có khai nguồn gốc.

**Cài:** repo **cài và chạy độc lập** được (plugin Claude Code, Codex, Antigravity, hoặc mở thẳng thư
mục repo — xem [`GUIDE.vi.md`](GUIDE.vi.md#cài-đặt)). Cài cùng OpcOS thì xưởng dùng trạm trong cây trạm
chung `<OPCOS_WORKSPACES>/_STUDIOS/agent-writing-studio` và nhận việc qua `--out`. Tìm hiểu OpcOS:
<https://opc-vn.github.io/opcos/>.

## Bàn giao

| Chiều | Ai | Đưa vào / nhận về |
|---|---|---|
| Vào | người dùng, hoặc repo team cần chữ (truyền thông, đào tạo, chăm sóc khách hàng, bán hàng…) | đề bài, tư liệu, bài mẫu, hồ sơ giọng nếu có; thư mục dự án qua `--out <thư mục>` |
| Ra | thư mục dự án được giao (`--out`) | bản `.docx` + `<tên>.provenance.json` (tự khai câu nào máy viết; khi có bản tự khai) + một dòng `DELIVERY` trong `PROJECT.md` (studio, ngày, file, sha256, mã phòng); không `--out` → `out/` của trạm |
| Ra (khi được nhờ) | người dùng | báo cáo phản biện theo barem (`critique.json`), báo cáo giám định (`report.md`) |
| Hạ nguồn | studio slide, studio giọng đọc, studio video | nhận chữ đã biên tập làm đầu vào |

## Thành phần anh em

Chỉ tên: `agent-slide-studio`, `agent-voice-studio`, `agent-video-studio`, `agent-marketing-team`,
`agent-academy-team`, `agent-customer-team`, `agent-sales-team`. Danh sách và trạng thái đầy đủ: nếu cài
cùng OpcOS, xem `registry.json` của OpcOS — file này không chép lại.

## Ngoài phạm vi

- Không đăng bài, không gửi bài ra ngoài thay người dùng.
- Không cho điểm tổng, không kết luận gian lận: giám định chỉ chỉ ra dấu hiệu kèm cách giải thích khác.
- Không viết văn xuôi khi bối cảnh chưa đủ hoặc dàn ý chưa được duyệt.
- Không giữ bài, hồ sơ giọng hay chân dung độc giả của người thật trong repo.
- Không làm slide, giọng đọc, video — đó là việc của các studio hạ nguồn.
