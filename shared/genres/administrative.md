# Hồ sơ thể loại: văn bản hành chính

Hồ sơ `administrative` dùng cho người soạn công văn, tờ trình, quyết định cá biệt quy định trực tiếp và biên bản cuộc họp. Barem (tiêu chí đánh giá của nhiệm vụ) được ưu tiên trong phạm vi quy định áp dụng.

## 1. Intent và bối cảnh

Trục 1 đọc mục này để chốt loại văn bản, người đọc, quyền ký và dữ liệu khung.

`applies` ghi nhóm theo Điều 2 Nghị định 30/2020/NĐ-CP.

Ghi câu trả lời và nguồn vào `intent.answers[]` của `context.json`. Mục ngoài phạm vi ghi «không áp dụng». Chỉ dùng dữ kiện người dùng cung cấp hoặc xác nhận. Chốt việc cần xử lý trong một câu. Bảng dưới tra theo thứ tự câu trong YAML.

Thiếu dữ kiện bắt buộc thì ghi `intent.unresolved[]` và dừng theo [luật phỏng vấn](../../skills/01-context-architect/references/01-brief-interview.md#luật-số-một-không-viết-gì-trước-khi-đủ). Số và ngày chưa cấp được để trống có đánh dấu. Tra căn cứ bằng skill `legal-sources` của `agent-legal-team`. Thiếu skill thì ghi «chưa kiểm hiệu lực».

### Câu hỏi → ô khung

| Mã | Nội dung | Ô | Điều kiện |
|---|---|---|---|
| Q01 | Nhóm đối tượng | `applies` | Bắt buộc. |
| Q02 | Loại văn bản | `document_type` | Bắt buộc, khớp khung mục 2. |
| Q03 | Tên bên ban hành | `org` | Bắt buộc. |
| Q04 | Cơ quan chủ quản trực tiếp | `parent_org` | Phải khai. `null` khi xác nhận không có. |
| Q05 | Số văn thư cấp | `number` | Có thể chờ cấp. |
| Q06 | Ký hiệu chính thức | `symbol` | Bắt buộc. Công văn dùng mã bên ban hành và đơn vị soạn hoặc lĩnh vực. Ba loại kia dùng mã loại và bên ban hành. |
| Q07 | Địa danh ban hành | `place` | Bắt buộc ngoài biên bản. |
| Q08 | Ngày ban hành | `date` | `yyyy-mm-dd` hoặc chờ cấp. Biên bản bỏ ô này. |
| Q09 | Trích yếu (tóm tắt nội dung chính) hoặc tên cuộc họp | `subject` | Bắt buộc. Sau «V/v» ở công văn, dưới tên loại ở ba loại kia. |
| Q10 | Thẩm quyền ban hành | `issuing_authority` | Chỉ hỏi và bắt buộc với quyết định. Ghi chức vụ người đứng đầu hoặc tên tập thể, cơ quan, tổ chức có thẩm quyền. |
| Q11 | Tiền tố ký của từng tầng | `signer_roles[].authority` | `signer_roles[]` tuỳ chọn với biên bản, bắt buộc khai với ba loại kia. Dùng `[]` khi ký không tiền tố. Một tầng có thể là `TM.`, `Q.`, `KT.`, `TL.` hoặc `TUQ.`. Hai tầng chỉ dùng `TM.` rồi `KT.` hoặc `TL.` rồi `KT.`. |
| Q12 | Tên hoặc chức vụ đi sau từng tiền tố | `signer_roles[].principal` | Hỏi riêng từng tầng đã khai. Sau `TM.` ghi tên tập thể, cơ quan, tổ chức. Sau `Q.`, `KT.`, `TL.`, `TUQ.` ghi chức vụ người đứng đầu tương ứng với tầng đó. |
| Q13 | Chức vụ của chính người ký | `signer_title` | Tuỳ chọn với biên bản, bắt buộc với ba loại kia. |
| Q14 | Họ tên người ký hoặc chủ tọa ký biên bản | `signer_name` | Bắt buộc. |
| Q15 | Họ tên thư ký ký biên bản | `recorder_name` | Bắt buộc với biên bản. |
| Q16 | Tờ trình gửi cấp trên | `to_superior` | Tờ trình phải khai có hoặc không. |
| Q17 | Người trực tiếp giải quyết | `addressees[]` | Bắt buộc cho công văn và tờ trình gửi cấp trên. |
| Q18 | Các dòng nhận theo thứ tự | `recipients[]` | Bắt buộc. Có «Kính gửi» thì «Như trên» đứng đầu. |
| Q19 | Tài liệu xác nhận quyền ký | `intent.answers[]` | Dữ liệu xác nhận quyền ký, ngoài các ô in. |
| Q20 | Dòng lưu | `recipients[]` | Dòng cuối. Xưởng kiểm tối thiểu «Lưu: VT». Phụ lục I, Mục II.9(d) nêu chữ viết tắt tên đơn vị soạn và số bản lưu. Lấy chữ viết tắt chính thức theo luật phỏng vấn, không tự suy từ tên. Mẫu biên bản có «Hồ sơ». |

`Q.` dùng khi được giao quyền cấp trưởng (quyền của người đứng đầu). Cấp phó được giao phụ trách, điều hành dùng `KT.` theo Phụ lục I, Phần I, Mục II.7(b).

Khi ký hai tầng, ghi hai mục theo thứ tự vào `signer_roles[]`, đủ `authority` và `principal` của từng tầng. Với `TM.` rồi `KT.`, hỏi tên tập thể và chức vụ người đứng đầu tập thể đó. Với `TL.` rồi `KT.`, hỏi chức vụ người đứng đầu cơ quan ở tầng một và chức vụ người đứng đầu đơn vị được giao ở tầng hai. Với cả hai cặp, ghi chức vụ thực tế của người ký riêng vào `signer_title`.

Danh sách kiểm biên bản gồm **thời gian bắt đầu, địa điểm, thành phần, chủ trì, thư ký, nội dung, giờ và ngày tháng năm kết thúc**. Ghi riêng bảy mục trong một câu trả lời. Xử lý từng mục thiếu theo luật phỏng vấn.

```yaml
required_inputs:
  - loai_van_ban_va_nhom_doi_tuong
  - muc_dich_va_du_lieu_vu_viec
  - du_lieu_khung_bat_buoc_theo_loai
  - nguoi_ky_va_quyen_ky
  - tham_quyen_ban_hanh_rieng_quyet_dinh
  - noi_nhan
  - can_cu_khi_can
intent_questions:
  - "Bên ban hành thuộc nhóm nào theo Điều 2 Nghị định 30 — cơ quan, tổ chức nhà nước hoặc doanh nghiệp nhà nước (mandatory), tổ chức chính trị, chính trị - xã hội, xã hội hoặc xã hội - nghề nghiệp áp dụng phù hợp (adapted), hay đơn vị ngoài các nhóm đó tự chọn theo mẫu, như công ty tư nhân (voluntary)?"
  - "Cần công văn, tờ trình, quyết định cá biệt hay biên bản?"
  - "Tên đầy đủ của cơ quan, tổ chức hoặc chức danh ban hành là gì?"
  - "Có cơ quan chủ quản trực tiếp không? Nếu có, tên ghi trên văn bản là gì?"
  - "Văn thư đã cấp số nào, hay số còn chờ cấp?"
  - "Ký hiệu chính thức của văn bản là gì?"
  - "Địa danh ban hành ghi thế nào?"
  - "Ngày ban hành đã được xác nhận là ngày nào, hay còn chờ?"
  - "Trích yếu là gì, hoặc cuộc họp có tên gì nếu lập biên bản?"
  - "Chỉ với quyết định, ai có thẩm quyền ban hành?"
  - "Trong signer_roles[], người ký ký không tiền tố, ký một tầng hay ký hai tầng? Tiền tố (authority) và tên tập thể hoặc chức vụ đi sau (principal) của từng tầng là gì?"
  - "Nếu ký TM. rồi KT., tập thể được thay mặt và chức vụ người đứng đầu tập thể đó là gì? Nếu ký TL. rồi KT., chức vụ người đứng đầu cơ quan ở tầng một và chức vụ người đứng đầu đơn vị được giao ở tầng hai là gì?"
  - "Chức vụ thực tế của người ký (signer_title) là gì?"
  - "Họ và tên đầy đủ của người ký là gì? Với biên bản, ai ký ở vị trí chủ tọa?"
  - "Ai là thư ký hoặc người ghi biên bản và ký ở vị trí thư ký?"
  - "Tờ trình có phải do cấp dưới gửi cấp trên không?"
  - "«Kính gửi» những ai trực tiếp giải quyết việc này?"
  - "Mục «Nơi nhận» có những dòng nhận nào, theo thứ tự nào?"
  - "Tài liệu nào xác nhận người ký được quyền ký văn bản này?"
  - "Dòng lưu ghi nơi lưu, chữ viết tắt chính thức của tên đơn vị soạn, số bản lưu và mục «Hồ sơ» nếu là biên bản như thế nào?"
  - "Người đọc cần xử lý hoặc xác nhận việc gì?"
  - "Khi cần, căn cứ nào cho nội dung? Riêng quyết định, căn cứ nào cho thẩm quyền ban hành? Tài liệu nào xác nhận từng căn cứ và đề nghị?"
  - "Với biên bản, bảy mục trong danh sách kiểm cuộc họp đã được ghi nhận thế nào?"
audience_fields:
  - nguoi_doc_chinh
  - vai_tro_xu_ly
  - viec_can_lam_hoac_xac_nhan
stop_if_missing:
  - "Chưa xác định loại văn bản, nhóm đối tượng hoặc nội dung cần xử lý"
  - "Thiếu người ký hoặc thiếu người ghi biên bản khi lập biên bản"
  - "Mọi loại: chưa xác nhận quyền ký hoặc chưa rõ người hay tập thể được đại diện khi có tiền tố ký"
  - "Riêng quyết định, chưa xác nhận thẩm quyền ban hành hoặc thiếu căn cứ về thẩm quyền đó"
  - "Thiếu nơi nhận hoặc người trực tiếp giải quyết khi phải có Kính gửi"
  - "Thiếu căn cứ về nội dung khi loại văn bản cần căn cứ"
  - "Thiếu ô khung bắt buộc theo loại văn bản hoặc thiếu dữ kiện bắt buộc của cuộc họp"
```

## 2. Khung viết

Trục 2 đọc mục này để chọn các phần của thân bài và biết điểm bắt đầu, kết thúc của từng loại.

| Loại | Thân bài bắt đầu | Thân bài kết thúc |
|---|---|---|
| Công văn | Việc cần trao đổi, sau «Kính gửi». | Đề nghị xử lý, kèm đầu mối hoặc thời hạn nếu có. |
| Tờ trình | Việc trình và lý do, sau trích yếu hoặc «Kính gửi» khi gửi cấp trên. | Đề nghị cần xem xét, quyết định. |
| Quyết định cá biệt | Căn cứ đầu tiên, sau dòng thẩm quyền ban hành. | Điều cuối, kể cả nội dung thi hành đã xác nhận. |
| Biên bản | «Thời gian bắt đầu» sau tên cuộc họp. | Câu ghi giờ và ngày tháng năm kết thúc cuộc họp. |

Kết thúc thân bài bằng dấu «./.» ngay sau chữ cuối, theo mẫu của cả bốn loại ở Phụ lục III. Phần chữ của Nghị định không nêu dấu này, nên bỏ nếu người dùng nói cơ quan họ không dùng. Bản chỉ nhận biên tập thì nhắc, không tự thêm.

Thân bài dừng trước khối ký và «Nơi nhận». Khung giữ Quốc hiệu, Tiêu ngữ, tên cơ quan, số và ký hiệu, địa danh và ngày ban hành, tên loại hoặc «V/v» kèm trích yếu, «Kính gửi», thẩm quyền ban hành của quyết định, khối ký và «Nơi nhận», theo loại. Giữ dữ kiện cuộc họp trong thân biên bản.

Trong thân quyết định, mỗi căn cứ là một đoạn Markdown cách nhau bằng dòng trống. Đặt «Theo đề nghị của» ở đoạn riêng nếu có dữ kiện, rồi đặt «QUYẾT ĐỊNH:» thành một đoạn riêng ngay trước các điều. Bảy phần biên bản theo mẫu 1.9. Cách chia ý công văn và tờ trình là gợi ý.

```yaml
structures:
  - id: cong-van
    parts: [viec_can_trao_doi, noi_dung_va_ly_do, de_nghi_xu_ly]
  - id: to-trinh
    parts: [viec_trinh_va_ly_do, phuong_an_va_noi_dung_trinh, de_nghi_xem_xet]
  - id: quyet-dinh
    parts: [can_cu_moi_can_cu_mot_doan, dong_quyet_dinh_dung_rieng, cac_dieu]
  - id: bien-ban
    parts: [thoi_gian_bat_dau, dia_diem, thanh_phan, chu_tri, thu_ky, noi_dung, gio_va_ngay_thang_nam_ket_thuc]
default_structure: cong-van
anti_llm_defaults:
  - "Mở bằng nhận định toàn cảnh không liên quan đến việc cần xử lý"
  - "Kết bằng lời đề nghị chung chung không nói việc cần làm"
  - "Gắn căn cứ, thời hạn hoặc kết luận cuộc họp chưa được xác nhận cho đủ mẫu"
outline_depth: 2
outline_layers:
  - "Các phần của thân bài theo loại văn bản"
  - "Dữ kiện, căn cứ hoặc nguồn biên bản cho từng phần"
```

## 3. Rubric chất lượng

Trục 3 đọc mục này để chấm từng tiêu chí bằng đoạn trích và kiểm nguồn của dữ kiện.

Đối chiếu tài liệu đã nhận. Ghi giới hạn nếu chỉ có thân bài.

```yaml
criteria:
  - id: purpose
    name: "Đúng việc cần xử lý"
    evidence: "Đoạn nêu việc cần giải quyết hoặc ghi nhận và đoạn chốt kết quả"
    question: "Người đọc biết chính xác phải xử lý hay xác nhận việc gì?"
  - id: sources
    name: "Dữ kiện và căn cứ có nguồn"
    evidence: "Nguồn của từng dữ kiện chính, từng căn cứ, từng đề nghị, quyền ký và thẩm quyền ban hành của quyết định"
    question: "Dữ kiện, căn cứ, đề nghị hay quyền ký nào thiếu nguồn, căn cứ nào chưa kiểm hiệu lực? Với quyết định, đã xác nhận thẩm quyền ban hành chưa?"
  - id: structure
    name: "Đúng phần và ranh giới"
    evidence: "Dòng mở, dòng kết, thứ tự các phần trong thân bài và vị trí thành phần khung nếu có"
    question: "Bản thảo có đủ đúng phần theo loại đã chọn và tránh lặp dòng thuộc khung không?"
  - id: precision
    name: "Diễn đạt rõ trách nhiệm và diễn biến"
    evidence: "Đoạn nêu hành động, chủ thể, điều kiện hoặc ghi nhận ý kiến có nguồn"
    question: "Có câu nào làm mơ hồ chủ thể, hiệu lực, hạn xử lý hoặc biến ý kiến thành kết luận chưa được chốt không?"
lenses: [task_response, claim_check, source_reliability]
blind_referee: true
```

## 4. Quy tắc biên tập

Trục 4 đọc mục này để làm câu rõ hơn và giữ nguyên các dữ kiện đã xác nhận.

Giữ động từ khi thay từ sẽ đổi ý. Ví dụ, rút câu đề nghị Phòng Mây Lam gửi bảng đối soát mà vẫn giữ việc, đơn vị và hạn.

```yaml
preserve:
  - "Tên cơ quan, họ tên, chức vụ, tư cách ký, số và ký hiệu văn bản, ngày ban hành, căn cứ, trích dẫn"
  - "Số liệu, thời gian, địa điểm, việc giao, chủ thể, đối tượng và điều kiện thi hành"
  - "Số điều, số khoản, ký hiệu điểm và thứ tự các phần của biên bản"
moves_allowed:
  - "Rút câu vòng và bỏ câu lặp ý khi giữ đủ dữ kiện"
  - "Tách câu dài để rõ chủ thể và hành động, giữ nguyên ý"
moves_forbidden:
  - "Thêm hoặc bớt dữ kiện, căn cứ, quyền ký, thẩm quyền ban hành của quyết định, lời phát biểu hoặc kết luận"
  - "Đổi mức độ yêu cầu, hiệu lực, thời hạn hoặc người chịu trách nhiệm"
  - "Chép thành phần của tệp khung vào thân bài"
tell_families: [T01, T08]
voice_priority: [writer_profile, genre_default]
```

## 5. Must-have cho forensics

Trục 5 đọc mục này để tiền đăng ký các phép đối chiếu và nhận diện công thức bình thường của thể loại.

Kết luận về nguồn gốc cần bằng chứng riêng.

```yaml
must_have:
  - level: core
    statement: "Thân bài nêu rõ việc cần xử lý hoặc sự việc đã ghi nhận, theo loại văn bản"
    verify: "Trích đoạn chốt việc và so với hồ sơ vụ việc hoặc ghi chép cuộc họp nếu có"
  - level: core
    statement: "Quyết định có khối căn cứ theo từng đoạn, dòng QUYẾT ĐỊNH đứng riêng và các điều"
    verify: "Với quyết định, ghi vị trí các phần, nguồn căn cứ và thẩm quyền ban hành. Ghi giới hạn nếu thiếu tài liệu"
  - level: core
    statement: "Biên bản có đủ bảy phần từ thời gian bắt đầu đến giờ và ngày kết thúc"
    verify: "Với biên bản, đối chiếu thứ tự các phần và diễn biến với ghi chép hoặc tài liệu họp nếu có"
  - level: minor
    statement: "Bản đọc có khung dùng các thành phần phù hợp với loại văn bản và mỗi thành phần xuất hiện đúng chỗ"
    verify: "So khung với loại đã chọn và đối chiếu dữ liệu ký, nơi nhận với nguồn. Ghi giới hạn nếu chỉ có thân bài"
genre_baseline:
  normal_signals:
    - "Nhãn thể thức và câu theo mẫu giống nhau giữa các văn bản cùng loại"
    - "Dòng Căn cứ, QUYẾT ĐỊNH và các điều đánh số theo mẫu"
    - "Các nhãn thời gian, thành phần, chủ trì và thư ký theo thứ tự của biên bản"
```
