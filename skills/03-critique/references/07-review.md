# Bằng chứng theo từng kết luận

Khóa bản phản biện độc lập trước khi xem hồ sơ của tác giả. Ghi câu hỏi, căn cứ, phản chứng, giới hạn và tiêu chí cho từng nhận xét. Mỗi nhận định thực chứng cần có vị trí kiểm tra như tên bảng, mục hoặc trang. Nếu nguồn nằm ở câu trước, ghi liên kết tường minh đến mục nguồn. Phân biệt số giả định, mã bài báo, ví dụ phép tính sai, kết quả quan sát, suy luận và kiến nghị.

Với thí điểm, nêu điều mà kết quả thuận lợi nhất vẫn không chứng minh được. Đối chiếu mục tiêu với yếu tố thay đổi giữa các nhóm. Nếu thiếu tham số, xác định ai phải chốt trước khi triển khai. Ghi phản đề mạnh nhất và bằng chứng có thể làm thay đổi kiến nghị.

Sau khi khóa, lấy `source_sha256` từ `python "<gốc_plugin>/shared/scripts/editorial.py" <bản.md>`, tóm tắt kết luận ở `summary`. Giữ đủ phiếu theo schema. Không gắn lại mã mới vào phiếu cũ. Lưu phiếu cũ theo phiên bản. Thay đổi nội dung hoặc nguồn cần xem lại phần ảnh hưởng. Nếu có `must_fix`, trả về đúng bước chịu trách nhiệm.

Khi chấm lại, làm theo [cách lưu phiếu](../../../shared/references/review-followup.md#lưu-phiếu-khi-kiểm-lại).
Khi trả kết quả, chép nguyên văn từng mục `limitations[]` từ phiếu đã khóa và so lại trước khi trả.
