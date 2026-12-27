# Bản đồ lỗi → cách sửa

Bản đồ đầy đủ **đã tồn tại** và không được chép lại ở đây:
`skills/05-forensics/references/10-report-template-and-fixes.md` **mục 3**, mười dòng, mỗi dòng ba cột
*lỗi · không nên · nên làm*.

File này chỉ làm một việc mà bản gốc không làm được: nối mỗi dòng của nó với **`tell_id`** trong
`shared/rules/vi-ai-tells.json`, để trục 4 đọc được cột `fix` và ghi đúng `tell_id` vào
`polish.diff.json`. Bản gốc viết cho người đọc báo cáo giám định; cột dưới đây viết cho người sửa.

Cách dùng: mở `references/10` §3 bên cạnh, tra dòng, rồi tra `tell_id` ở đây.

## Thứ tự sửa: cụm trước, lẻ sau

Trục 5 chỉ cộng điểm cho tín hiệu **đứng cụm** (≥2 họ trong một đoạn, hoặc một họ lặp ≥3 lượt toàn
bài — xem `skills/05-forensics/references/09-agent-first-scoring.md` mục 1b). Trục 4 dùng đúng cái
ranh giới ấy để **xếp thứ tự việc**, vì cùng một lý do: cụm mới là chỗ văn thật sự hỏng.

- **Lượt một sửa theo cụm.** Trước khi động vào câu nào, đánh dấu mỗi đoạn bằng số họ tín hiệu có
  trong nó và số lượt của họ dày nhất. Sắp đoạn theo mật độ giảm dần rồi sửa từ đầu danh sách. Đoạn
  dày tín hiệu gần như luôn là đoạn không có ý — sửa nó bằng cách viết lại quanh ý chính, không phải
  bằng cách gạch từng cụm.
- **Tell lẻ để lượt hai cân nhắc.** Một khuôn xuất hiện đúng một lần, trong một đoạn không có họ nào
  khác, thì mặc định **để nguyên**. Ở lượt hai mới hỏi: câu này có khó đọc cho người đọc thật không?
  Có thì sửa và ghi `reason` theo lợi ích người đọc; không thì bỏ qua. Sửa một khuôn lẻ chỉ vì nó có
  trong danh mục là dọn theo bảng đếm, không phải biên tập — và nó hay xoá mất nhịp riêng của tác giả.
- Đoạn đã sửa xong ở lượt một thì không mở lại cấu trúc ở lượt hai (luật của
  [quy trình hai lượt](01-two-pass-process.md) §3).

| Dòng ở `references/10` §3 | `tell_id` | Ghi chú riêng của trục 4 |
|---|---|---|
| Câu đệm / rỗng | `T03`, `T23`, `T24` | Ở thể loại mà `genre_baseline` của `T23` kê tên, chỉ sửa khi cụm đệm thay cho một phép đối lập thật |
| Danh từ hoá dày | `T13` | Trùng counter `NOMINAL`. Có `genre_baseline`; đọc mục 5 của `03-anti-overcorrection.md` trước khi coi là lỗi |
| Khuôn `không chỉ X mà còn Y` lặp | `T09` | Trùng counter `TEMPLATES`. Giữ một lần có tác dụng, các lần sau viết quan hệ trực tiếp |
| Gloss tiếng Anh dày | *(không có tell riêng)* | Counter `G2.english_gloss`. Giữ lần đầu của thuật ngữ cần thiết; bỏ chú giải lặp |
| Nguồn mơ hồ | `T05`, `T02` | `T02` là khoe tên báo thay cho nguồn. **Tuyệt đối không bịa nguồn cho vừa câu** — chuyển sang danh sách "khẳng định chưa có nguồn" |
| Số liệu không nguồn | `T05` | Counter `G3.unsourced_numbers`. Không làm tròn, không xoá đơn vị — cả hai đều chạm vùng bảo vệ |
| Đoạn quá cân đối | `T10`, `T16` | `T10` có baseline ở 3 thể loại. **Không chèn câu ngắn ngẫu nhiên**; `polish_check.py` cảnh báo đúng hành vi này |
| Giọng đổi giữa các phần | *(không có tell riêng)* | Chọn baseline của tác giả rồi sửa riêng khối lệch. Không làm phẳng cả bài |
| Thiếu chuẩn thể loại | `T06`, `T25` | Đây là lỗ hổng **nội dung**, không phải lỗi văn phong. Giữ khung, bơm nội dung; không thêm câu chung chung cho đủ mục |
| Kết luận recap máy móc | `T29`, `T31`, `T25`, `T32` | `T31` là chỗ dễ sửa oan nhất: câu Link của PEEL là cấu trúc bắt buộc, xem `03-anti-overcorrection.md` mục 2.4 |

Họ tell không có trong bảng: đọc thẳng cột `fix` của nó trong `shared/rules/vi-ai-tells.json`.

**Luật ghi `tell_id`:** chỉ ghi khi nhát sửa thật sự thuộc họ đó. Sửa vì lý do văn phong thuần tuý thì
ghi `null` — `polish.schema.json` nói rõ `null` là hợp lệ và trung thực hơn gán bừa một tell. Đừng
biến `tell_id` thành chỉ tiêu.
