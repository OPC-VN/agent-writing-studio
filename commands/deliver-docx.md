---
description: Deliver a reviewed Word document with version-bound provenance and explicit disclosure settings.
argument-hint: "[slug ca hoặc file .md] [thư mục dự án nhận bản giao (--out)]"
---

Người dùng muốn **giao bản docx**: **$ARGUMENTS**

## Trước khi giao

Đọc [hướng dẫn hồ sơ phiên bản](../GUIDE.vi.md#kiểm-tra-bản-giao). Bản hoàn chỉnh bắt buộc dùng
`--review` với `--provenance`. Sau biên tập, chấm lại và đọc độc lập bản cuối, rồi giám định trước khi giao. Thiếu phiếu, khác phiên bản hoặc hết lượt mà còn việc cần sửa thì
chỉ xuất bản xem trước theo yêu cầu và ghi rõ giới hạn. Phiếu đọc còn câu hỏi chưa có thông tin trả lời
cũng vậy, kể cả khi người dùng muốn để ngỏ. Chưa có ca dùng thử nào đi trọn từ lời giao đến bản Word
có biên nhận. Không tự làm phiếu phản biện thay người đọc.
Giữ bản gốc và chọn tên mới nếu đã có tệp. Chỉ dùng `document-only` theo yêu cầu khi được phép.
Nếu đã kiểm lại, dùng [phiếu mới của đúng bản giao](../shared/references/review-followup.md#lưu-phiếu-khi-kiểm-lại).
Chế độ `author-original` phải có `--original`, giữ nguyên cả ký hiệu văn bản. Không xóa công bố bắt buộc.
Với `author-only`, hỏi tác giả xác nhận không câu nào do máy viết hay sửa trên đúng bản giao. Sau đó mới ghi
`author_confirmation` trong `review-manifest.json` với `no_machine_written_or_edited_sentences: true`
và `source_sha256` của bản giao. Agent không xác nhận thay. Đổi nội dung thì hỏi lại.
Về quy cách chữ, xem [hướng dẫn chọn chuẩn](../shared/references/vi-text-format.md).

## Việc của lệnh này

Chạy `shared/scripts/export_docx.py` để biến bản Markdown cuối thành `.docx` đúng quy cách văn bản
tiếng Việt (Times New Roman 13pt, giãn dòng 1,5, lề trên/dưới 2cm · trái 3cm · phải 2cm, heading
đậm 14–16), rồi **đặt bản giao vào đúng thư mục người dùng đang làm việc**.

```bash
python "<gốc_plugin>/shared/scripts/export_docx.py" <file.md> --out "<thư-mục-dự-án>" --review <review-manifest.json> --provenance <sidecar.json> --delivery full
```

`--out` nhận thư mục (tên file lấy theo file nguồn) hoặc đường dẫn `.docx` cụ thể. Khi `--out` là
**thư mục dự án** — đã có `PROJECT.md`, hoặc nằm trong cây trạm chung của hệ sinh thái, hoặc trong
ô `dev_cases` — script nối **một dòng `DELIVERY`** vào `PROJECT.md` (chưa có thì tạo). Thư mục riêng
khác nhận Word và hồ sơ nếu đủ điều kiện kèm theo, không bị thêm `PROJECT.md`:

```
- DELIVERY; studio=agent-writing-studio; date=<YYYY-MM-DD>; file=<tên>.docx; sha256=<băm file>; code=<NN.MM hoặc ->
```

`code` là mã phòng/nhóm khi đường nằm dưới `NN_<TÊN>/MM_<TÊN>` (ví dụ `03_MARKETING/01_CAMPAIGNS` →
`03.01`); không nằm dưới phòng nào thì `-`. Không có `--out` → script tự tìm ô `exports` của trạm
hoặc dùng `workspaces/out/` ở chế độ mặc định, không tạo `PROJECT.md`. Tra ô bằng
`python "<gốc_plugin>/scripts/station_resolve.py" slot exports` hoặc
`python "<gốc_plugin>/scripts/station_resolve.py" slot dev_cases` khi kiểm vùng giao thử.

## Đầu vào

Có trạm thì chạy `python "<gốc_plugin>/scripts/station_resolve.py" slot work` và thêm `<slug>/`
vào đường trả về. Chế độ mặc định của xưởng dùng `./workspaces/<slug>/`. Từ thư mục ca:

- `polished.md` — bản đã biên tập; chưa có thì chỉ xuất `draft.md` làm **bản xem trước**, không `--review`
  (đường đó đòi hồ sơ khai `stylometric_polish: true`), và **nói rõ đang giao bản chưa biên tập**, kèm lệnh
  `/agent-writing-studio:04-humanize <slug>`. Không khai `true` cho bản chưa qua trục 4. Riêng `author-only`
  giao bản gốc bằng `--review` và `--original`, hồ sơ khai `stylometric_polish: false`. Bài ngoài không có
  `polished.provenance.json` cũng chỉ xuất **bản xem trước**, không `--review`, không `--provenance`, và nói rõ bài
  đã qua biên tập máy mà không có bản tự khai. Đề nghị người dùng báo lại điều này cho người nhận.
- `polished.provenance.json` — sidecar tự khai nguồn gốc.

Không có file `.md` nào để giao thì dừng và nói rõ thiếu gì cùng lệnh sinh ra nó. **Không tự viết
lại bài** để có cái mà xuất.

- Có `--review` mà thiếu `review-manifest.json` hoặc hồ sơ nguồn gốc `--provenance` thì lệnh dừng, không xuất Word.
- Không có `--review` thì lệnh chỉ xuất bản xem trước và cảnh báo chưa xác nhận phản biện. Không coi tệp Word này là bản giao.

Bản giao có khung Nghị định 30 dùng `--layout nd30 --layout-data <tệp.json>` với tệp khung đã khóa.
Ở bước giao không soạn hay sửa tệp này. Thiếu tệp hoặc lệch mã thì quay lại [bước đọc duyệt khung](../skills/05-forensics/references/06-final-reading.md#soạn-khung-trước-khi-khóa-phiếu-đọc).
Chế độ `author-only` không giao kèm khung.

Nếu chỉ xuất bản xem trước, có thể soạn khung tại chỗ theo hướng dẫn trên. Bản xem trước có khung
in `BẢN XEM TRƯỚC, CHƯA KIỂM` cuối mỗi trang và không ghi
`DELIVERY` vào `PROJECT.md`. Nếu chọn `--provenance`, dùng hồ sơ tự khai chưa có ô `document` hay `layout`.

Bản xem trước không cần xác nhận của tác giả. Lệnh vẫn xuất Word và nêu lý do bỏ hồ sơ khi hồ sơ khai toàn bộ do người viết, có JSON lỗi hoặc tỷ lệ không hợp lệ. Bỏ hồ sơ `author-only` kể cả khi không khai tỷ lệ. Hồ sơ khác không khai tỷ lệ được chép nguyên byte khi là đối tượng JSON hợp lệ và phần `origin`, nếu có, là đối tượng. Chỉ định `--provenance` thì tệp hồ sơ phải tồn tại và đọc được trước khi xuất Word. Bỏ tùy chọn này để chỉ xuất Word xem trước. Ghi rõ bản chưa kiểm.

## Đích giao — chỗ hay làm sai nhất

- Bản giao ghi **CHÍNH XÁC vào thư mục người dùng yêu cầu hoặc đang làm việc** (`--out`), không phải station.
  Với `--review`, thư mục đó không được là thư mục ca hay thư mục chứa thư mục ca: script dừng, không ghi gì.
  Gặp vậy thì hỏi người dùng chọn thư mục khác, ví dụ một thư mục con riêng cho bản giao.
- Chỉ có **hai chỗ** được ghi: thư mục `--out`, hoặc ô `exports` của trạm (`workspaces/out/` ở chế độ mặc định). Đích nằm trong trạm mà ngoài
  ô `exports` (ví dụ ô `work` hoặc `corpus`) hay nằm trong cây source của repo → script **từ chối, mã thoát 2,
  không ghi gì**. Nói lại lý do cho người dùng, đừng tìm đường vòng. Riêng ô `dev_cases` (vùng
  UAT/QA của sprint) được nhận như một thư mục dự án thử — **chỉ cho ca thử khi sửa repo; không
  giao bài thật vào đó** (vùng này bị dọn khi đóng sprint).
- `<trạm>` (`.writing`) là **xưởng cục bộ của agent**: mọi file làm việc ở lại đó, và
  **không bắt người dùng mò vào đó lấy bài**.
- Người dùng chưa nói giao vào đâu → **hỏi một câu**. Chỉ khi họ nói không quan tâm mới để ở
  ô `exports` của trạm (`workspaces/out/` ở chế độ mặc định) rồi báo đường dẫn tuyệt đối.
- Thiếu `python-docx` → script báo `pip install python-docx`. Nói lại nguyên văn, đừng lặng lẽ giao
  bản `.md` thay thế.

## Đầu ra

Báo đường dẫn Word, hồ sơ nội bộ và hồ sơ giao kèm (mặc định), cùng dòng `DELIVERY` nếu có.

## Chỉ làm đúng bước này

Chỉ xuất và giao. Không sửa chữ trong bài (đó là `/agent-writing-studio:04-humanize`), không giám định
lại, không tự chạy lại chuỗi để "cho chắc".

## Tóm tắt cho `/agent-writing-studio:list`

- **Trục:** giao hàng (sau Y4)
- **Làm gì:** md → docx đúng quy cách Việt, đặt vào thư mục người dùng. Chế độ giao đủ hồ sơ kèm sidecar (khi có bản tự khai). Bản xem trước chỉ kèm hồ sơ đủ điều kiện.
- **Cần đầu vào:** `polished.md`. Hồ sơ nguồn gốc (`polished.provenance.json`) bắt buộc khi giao có kiểm, tuỳ chọn khi xem trước.
- **Ra file:** `<tên>.docx`. Chế độ giao đủ hồ sơ tạo thêm `<tên>.provenance.json` (khi có bản tự khai). Ghi dòng `DELIVERY` nếu `--out` là thư mục dự án. Không có `--out` thì dùng ô `exports` (`workspaces/out/` ở chế độ mặc định).
