# Chống khuôn LLM — áp ngay khi sinh, không đợi trục 4

Trục 4 sửa văn **sau khi đã có bản thảo**. Nhưng có một loại lỗi mà sửa sau là quá muộn: khuôn.
Một mở bài toàn cảnh, một kết bài kêu gọi chung chung, một chuỗi "Tác giả A cho rằng… Tác giả B cho
rằng…" — chúng không phải lỗi câu chữ, chúng là **chỗ đứng của cả đoạn**. Sửa chúng ở trục 4 nghĩa
là viết lại đoạn, và viết lại đoạn ở cuối dây chuyền thì bằng chứng ở tầng ba của outline thường
rơi mất trong lúc viết lại.

Nên trục 2 nhận danh sách này **trước khi gõ câu đầu tiên**, ở bước nạp hồ sơ.

---

## 1. Nguồn của danh sách

Hai nguồn, gộp lại, không có nguồn thứ ba:

1. **`anti_llm_defaults[]` ở `§2` của hồ sơ thể loại đang dùng.** Đây là nguồn chính. Danh sách khác
   nhau theo thể loại và **hồ sơ là thứ quyết định** — trục 2 không mang danh sách của thể loại này
   sang thể loại khác.
2. **Bốn họ tell chuyển sang được mọi thể loại** trong
   [`shared/rules/vi-ai-tells.json`](../../../shared/rules/vi-ai-tells.json): `T25`, `T27`, `T28`,
   `T32`. Bốn họ này khác phần còn lại của danh mục ở một điểm: chúng mô tả **một câu được đặt vào
   chỗ nào**, chứ không mô tả một cách dùng từ. Câu đặt sai chỗ thì phải không sinh ra nó, chứ không
   phải sinh ra rồi gỡ.

Danh mục tell **không phải danh sách từ cấm**. Mỗi mục là một họ tín hiệu kèm phản chứng tiếng Việt,
và chưa mục nào được xác nhận — dùng để **nhận ra khuôn khi mình sắp viết nó**, không
dùng để buộc tội văn bản của ai.

## 2. Bốn họ tell áp cho mọi thể loại

| Tell | Khuôn | Thay bằng |
|---|---|---|
| `T25` — kết lạc quan chung chung | Kết bài quay về lời hứa tương lai tươi sáng không gắn với luận điểm nào phía trên | Một điều kiện kiểm được: ai làm, mốc nào, không đạt thì sao |
| `T27` — giả vờ tiết lộ chân lý | Dựng ra "sự thật ít ai dám nói" rồi tiết lộ một điều hiển nhiên | Bỏ lời dẫn. Còn lại là điều hiển nhiên thì xoá; là điều bất ngờ thật thì để nó tự đứng |
| `T28` — báo trước ý kế tiếp | Câu chỉ để báo mình sắp nói gì, không mang nội dung | Để tiêu đề mục làm việc đó. Giữ lại chỉ khi câu dẫn nêu một quy tắc đọc mà tiêu đề không nêu được |
| `T32` — châm ngôn dựng theo công thức | Câu đối xứng nghe hay, không kiểm được, không thêm thông tin | Mệnh đề nói đúng điều muốn nói. Trích tục ngữ có sẵn thì giữ và ghi rõ là trích |

## 3. Danh sách theo thể loại

Đọc `anti_llm_defaults[]` của **một** thể loại đang viết **trước khi viết**; **nguồn thật vẫn là `§2` của hồ sơ**.
Không mang danh sách của thể loại này sang thể loại khác.

**Bốn thể loại VN đặc thù không có danh sách riêng.** `commentary`, `thesis-proposal`,
`internship-report`, `teaching-initiative` là hồ sơ `partial` — chỉ có §5; trục 2 theo `write_with` của
chúng: dùng `§2` của hồ sơ đầy đủ đó và không được tự suy ra danh sách khuôn cho bốn thể loại này. Ghi vào
`self_checks[]` của `draft.meta.json`:
`{"name": "write_with", "passed": true, "detail": "dùng §2 của <slug>"}`. Đồng thời nói với người dùng một câu:
thể loại này chưa có hồ sơ viết riêng, đang dùng hồ sơ <slug>.

## 4. Áp ở tầng nào

Khuôn không sống ở tầng câu, nên đừng đợi tới tầng câu mới gỡ:

| Tầng | Áp cái gì |
|---|---|
| **Tầng 1 outline** — luận đề, ý chính | Ý chính nào chỉ là một chủ đề chứ không phải mệnh đề cãi được → khuôn mở bài toàn cảnh sẽ mọc ra từ chính chỗ ấy |
| **Tầng 2 outline** — đoạn | Quan hệ thật giữa hai đoạn phải được khai. Khai rồi thì không có chỗ cho "Bên cạnh đó" khi quan hệ thật là đối lập. Đoạn kết khai "trả lời đề bằng gì" thì `T25` không mọc được |
| **Tầng 3 outline** — bằng chứng | Chỗ trống ở tầng ba là nơi sinh ra "nhiều nghiên cứu đã chỉ ra" và khuôn "cần có thêm nghiên cứu trong tương lai". Hạ mức khẳng định hoặc báo lên, đừng lấp bằng câu |
| **Khi viết prose** | `T27`, `T28`, `T32` — ba họ này chỉ xuất hiện ở tầng câu, và ba câu hỏi để bắt chúng: *câu này có nội dung không? bỏ đi bài có mất gì không? nó nói được điều gì mà tiêu đề chưa nói?* |
| **Vòng đánh giá** | Cửa số 3 của [`02-revise-evaluate-keep-loop.md`](02-revise-evaluate-keep-loop.md): bản mới kéo khuôn nào vào thì thua bản cũ |

## 5. Ba luật giữ cho việc này không thành báo oan

1. **`genre_baseline` thắng danh sách này.** `§5` của hồ sơ khai tín hiệu nào là bình thường ở thể
   loại đó thì tín hiệu ấy **không phải khuôn cấm**. Báo cáo thực tập có mục "kết quả – tồn tại –
   phương hướng" là khung được dạy, không phải khuôn máy: giữ mục, chỉ thay nội dung rỗng bằng nội
   dung thật. Trục 4 đã trả giá một ca giám định để rút ra luật này
   ([`04-humanizer/references/03-anti-overcorrection.md`](../../04-humanizer/references/03-anti-overcorrection.md));
   trục 2 không được phạm lại nó ở đầu dây chuyền.
2. **Cụm quy ước của thể loại không phải khuôn.** "Nghiên cứu này nhằm", "Kết quả cho thấy",
   "Bảng 1 trình bày" là cách viết chuẩn của bài nghiên cứu tiếng Việt. `research.md` `§5` khai
   chúng là bình thường.
3. **Bài mẫu của người viết thắng cả hai.** `writer_profile_ref` trỏ tới hồ sơ có `pet_templates[]`:
   khuôn nào là thói quen thật của tác giả, thấy ở từ hai bài trở lên, thì đó là **giọng**, không
   phải khuôn máy. Thứ tự ưu tiên nằm ở `voice_priority` trong `§4` của hồ sơ thể loại.
