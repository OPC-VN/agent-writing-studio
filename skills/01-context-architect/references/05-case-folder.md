# Thư mục ca — nơi ghi `context.json`

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work --ensure` và thêm
`<slug>/` vào đường trả về. Chế độ mặc định của xưởng dùng `./workspaces/<slug>/`.

Chưa có slug thì đề xuất một slug kebab-case từ đề bài và xác nhận với người dùng trước khi tạo
thư mục.

Thư mục ca đã có `context.json` thì không ghi đè im lặng: nói rõ đã có, hỏi người dùng muốn bổ sung
hay dựng lại từ đầu.
