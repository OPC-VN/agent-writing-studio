# Agent Writing Studio — tài liệu

[English](index.md) · **Tiếng Việt**

Xưởng viết tiếng Việt do AI agent vận hành, từ trang trắng đến bản giao: dựng bối cảnh, cùng viết và
khai rõ từng câu máy viết, phản biện theo từng tiêu chí, biên tập về giọng của chính bạn, và giám định
bằng nguồn gốc văn bản thay vì điểm của máy dò.

| Bắt đầu | Trả lời câu hỏi gì |
|---|---|
| [Hướng dẫn cài và dùng](../GUIDE.vi.md) | Cài trên Windows hay macOS, chọn ứng dụng AI, làm bài đầu tiên mười phút, rồi đi một ca trọn năm trục |
| [README](../README.vi.md) | Xưởng làm gì, cho ai, và ranh giới đạo đức |
| [Xử lý sự cố](troubleshooting.md) | Triệu chứng → nguyên nhân → cách xử lý, bắt đầu từ `python studio.py doctor` |

| Tham khảo | Trả lời câu hỏi gì |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Vì sao là năm skill cộng dữ liệu thể loại, file nào là nguồn sự thật của cái gì |
| [`SCORING.md`](SCORING.md) | Điểm dấu hiệu S và độ phủ C của trục giám định, ngưỡng và mẫu báo cáo |
| [`CITATION-TOOLS.md`](CITATION-TOOLS.md) | Công cụ tra nguồn, giấy phép và giới hạn gọi API (chép từ tháng 8/2026, chưa kiểm lại) |
| [`GENRES.md`](GENRES.md) | Cách soạn một hồ sơ thể loại mới |
| [`vi-text-format.md`](../shared/references/vi-text-format.md) | Bài này theo chuẩn chữ nào, ai bắt buộc, viết hoa và ghi số ngày ra sao |
| [`commands.md`](commands.md) | Bảy lệnh chạy lẻ từng bước và thứ tự chạy |
| [`samples/`](samples/README.md) | Một ca mẫu tổng hợp kèm bản chấm kỳ vọng, `doctor` kiểm offline |
| [`VISION.md`](VISION.md) | Tầm nhìn gốc của chủ repo: ma trận 5 giai đoạn × 5 loại hình, viết trước khi có dòng code nào |

Tài liệu tham khảo hiện viết bằng tiếng Việt; GUIDE và README có cả hai ngôn ngữ.

## Không có ở đây

`plans/` và `results/` là **nhật ký làm việc của xưởng** (spec từng đợt, danh sách việc, nhật ký cổng
duyệt, số đo thô). Chúng nằm ở sổ riêng của tác giả, ngoài repo; `.gitignore` chặn hai tên này để chúng
không lọt vào repo public. Đó là ghi chép quy trình, không phải tài liệu người dùng — kết luận đáng giữ
đã viết lại vào README, `ARCHITECTURE.md` và `SCORING.md`. Khi một tài liệu nhắc «nhật ký cổng nội bộ»
hay «sổ đo nội bộ», đó là con trỏ tới hai thư mục này, cố ý không đặt liên kết.
