# Kiểm chứng trích dẫn & con số — tầng bằng chứng CỨNG

Đây là tầng **duy nhất** cho ra khẳng định nhị phân kiểm chứng được: nguồn đó tồn tại hoặc không.
Mọi tầng khác chỉ cho ra xác suất.

---

## Luật vàng

> **`not_found` KHÔNG đồng nghĩa `bịa`.**
> Mọi cơ sở dữ liệu đều thiếu sót, index không đầy đủ, metadata lệch. Chỉ được ghi **"bịa đặt"**
> sau khi **con người** đã tra tay trên nhiều nguồn và không thấy.

Bốn trạng thái bắt buộc, không được gộp:
`verified` · `not_found` · `ambiguous` · `service_unavailable`

---

## Phân tầng nguồn Việt Nam

| Tier | Loại nguồn | Cách xử lý |
|---|---|---|
| **A** | Có DOI / arXiv ID / PMID / ISBN | Tra tự động (Crossref, OpenAlex, Semantic Scholar, Open Library) |
| **B** | Tạp chí VN có website | VJOL `vjol.info.vn`, VCGate `vcgate.vnu.edu.vn`. ⚠️ **Độ phủ rất hạn chế** — chỉ ~83/600 tạp chí VN đủ chuẩn được index. **"Không thấy trên VCGate" gần như không có giá trị chứng minh gì.** |
| **C** | **Văn bản pháp quy VN** | Verify bằng **số hiệu + ngày ban hành + cơ quan ban hành**. LLM bịa số hiệu rất giỏi và **rất dễ bắt** — đây là chỗ bắt hallucination sạch nhất cho bài tiếng Việt |
| **D** | Giáo trình nội bộ, kỷ yếu không xuất bản, luận văn thư viện | Chỉ ở `priority_check` hoặc `verified_fabrication` mới xin tác giả ảnh bìa và trang trích. Cho thời gian hợp lý; chưa nộp được thì ghi «chưa kiểm chứng», không suy ra bịa. Các mức khác ghi giới hạn khi thiếu tư liệu. |

---

## Pattern nguy hiểm nhất — "chimeric citation"

Tác giả **có thật** + tạp chí **có thật** + **sai năm / số / trang**. Hoặc ghép tên tác giả A với bài
của tác giả B. Nó vượt qua kiểm tra "tác giả có tồn tại" nhưng **chết ở kiểm tra metadata khớp**.

→ Chấm điểm riêng cho từng thành phần: `title` · `author` · `year` · `venue`.

---

## Con số không nguồn — đường điều tra rẻ nhất

Dấu hiệu con số gắn theo phản xạ: xem [rubric](01-rubric-5-axes.md) trục 5.

**Quy trình:** lập bảng số chưa có nguồn để tự kiểm. Chỉ ở `priority_check` hoặc `verified_fabrication` mới yêu cầu tác giả trưng nguồn.
Đây **không phải buộc tội** — đây là thủ tục học thuật hợp lệ. Kết quả có ba khả năng: có nguồn thật
(tín hiệu đảo chiều), không nhớ nguồn (suy yếu nhưng không kết luận), hoặc nguồn không tồn tại (bằng chứng cứng).

---

## Công cụ

Tra tay hoặc bằng công cụ người dùng đã có; giới hạn gọi của từng API đọc ở tài liệu hiện hành của nó.
Hallucinator dùng giấy phép AGPL-3.0 — **không nhúng vào dịch vụ cho trường**.
