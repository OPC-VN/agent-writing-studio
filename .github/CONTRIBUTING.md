# Đóng góp cho agent-writing-studio

Cảm ơn bạn muốn góp sức. Repo là bộ hướng dẫn cho AI agent viết chữ tiếng Việt; đóng góp có ích nhất
thường là **báo lỗi có ví dụ** và **đề xuất thể loại** (một file dữ liệu ở `shared/genres/`).

## Báo lỗi, đề xuất

- Mở issue bằng mẫu **Bug report** để báo lỗi hoặc **Feature request** để đề xuất.
- Kèm lệnh đã chạy và kết quả `python studio.py doctor` (chép nguyên các dòng `PASS`/`WARN`/`FAIL`).
- **Không dán bài, hồ sơ giọng hay dữ liệu của người thật** vào issue. Cần ví dụ thì tự soạn một đoạn
  ngắn.

## Gửi thay đổi

1. Tạo nhánh từ `main`, sửa, rồi chạy cả hai bộ test — hai con số phải bằng nhau:

   ```
   pip install -r requirements-dev.txt
   python -m pytest tests -q
   python -m unittest discover -s tests -t .
   ```

2. Giữ luật của repo ([`AGENTS.md`](../AGENTS.md) mục 4). `SKILL.md` tối đa 550 từ và 5.000 byte
   sau khi chuẩn hoá xuống dòng LF. Trường `description` của skill và lệnh tối đa 350 ký tự.
   Frontmatter viết bằng tiếng Anh, thân bài bằng tiếng Việt. Mã phải chạy được trên Windows và macOS.
   Không đưa tên người thật hay đường dẫn riêng của máy vào file.
3. Mở pull request, nói ngắn đổi gì và vì sao. CI chạy trên Windows và macOS; chủ repo duyệt rồi mới
   gộp.

Mọi đóng góp phát hành theo giấy phép MIT của repo ([`LICENSE`](../LICENSE)).
