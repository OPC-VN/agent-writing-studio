# Công cụ tra nguồn và giới hạn gọi API

Số liệu chép từ bản tháng 8/2026, chưa kiểm lại; đọc tài liệu hiện hành trước khi dùng.

## Công cụ

| Công cụ | License | Ghi chú |
|---|---|---|
| [RefChecker](https://github.com/markrussinovich/refchecker) | MIT | `pip install academic-refchecker` · có installer Windows · tra Semantic Scholar + OpenAlex + Crossref + DBLP + ACL · nhận PDF, fallback GROBID |
| [GROBID](https://grobid.readthedocs.io/en/latest/Grobid-docker/) `0.9.1-crf` | Apache-2.0 | Docker ~500MB · CPU · RAM 3GB. **Chọn `-crf` không phải `-full` (8GB)** — GPU qua container không hỗ trợ trên Windows |
| Hallucinator | 🔴 AGPL-3.0 | 12+ nguồn nhưng AGPL — **không nhúng vào dịch vụ cho trường** |

## Giới hạn gọi API (chép tháng 8/2026)

| API | Giới hạn |
|---|---|
| **Crossref** | Đổi từ 01.12.2025: public **5 req/s** (bản ghi đơn), **1 req/s** (list). Polite pool 10/3 — vào bằng tham số `mailto=` |
| **OpenAlex** | **Bắt buộc API key từ 13.02.2026** (miễn phí, phải đăng ký) |
| **PubMed** | 3 req/s → **10 req/s** có key |
| **arXiv** | **1 request / 3 giây**, 1 connection |
| **Semantic Scholar** | ⚠️ Nguồn mâu thuẫn (1 RPS vs 5.000/5 phút) — **tự đo trước khi thiết kế nhịp gọi** |
