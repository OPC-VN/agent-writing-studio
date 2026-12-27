---
description: List every agent-writing-studio command with its axis, inputs and output artifacts, read live from the command files
argument-hint: [để trống, hoặc tên một lệnh muốn xem kỹ]
---

Người dùng muốn xem **danh sách lệnh** của agent-writing-studio: **$ARGUMENTS**

## Cách dựng bảng — đọc động, KHÔNG chép cứng

Bảng dưới đây **không được viết sẵn trong file này**. Một bảng chép cứng và bảy file lệnh là hai
nguồn sự thật, và chúng sẽ lệch nhau ngay lần sửa đầu tiên.

1. Liệt kê mọi file `*.md` **trong cùng thư mục với chính file lệnh này** (thư mục `commands/` của
   repo/plugin; dạng plugin là `${CLAUDE_PLUGIN_ROOT}/commands/`), **bỏ `list.md`**.
2. Với mỗi file, đọc:
   - `description:` trong frontmatter — mô tả tiếng Anh, dùng để định tuyến;
   - mục **`## Tóm tắt cho /agent-writing-studio:list`** ở cuối file — bốn dòng
     `Trục` · `Làm gì` · `Cần đầu vào` · `Ra file`.
3. Sắp theo thứ tự chuỗi công việc — số đầu tên file chính là số trục: `01-context` →
   `02-draft` → `03-critique` → `04-humanize` → `05-audit` → `deliver-docx`. File nào không
   nằm trong thứ tự đó thì xếp cuối theo tên.
4. In một bảng Markdown năm cột: **Lệnh · Trục · Làm gì · Cần đầu vào · Ra file gì**. Cột *Lệnh* ghi
   đủ namespace: `/agent-writing-studio:<tên>`.

File nào thiếu mục tóm tắt: vẫn liệt kê, điền `—` vào ô thiếu và **nói rõ file nào thiếu** thay vì
tự nghĩ hộ nội dung.

`$ARGUMENTS` có tên một lệnh: in bảng như trên, rồi đọc trọn file lệnh đó và tóm tắt kỹ phần
*Đầu vào* và *Chỉ làm đúng bước này*.

## Nói kèm các điều sau, mỗi điều một dòng

- **Mỗi lệnh chạy độc lập được giữa chừng.** Thiếu artifact của bước trước thì lệnh đó nói rõ thiếu
  gì và lệnh nào sinh ra nó — **không** tự chạy lại cả chuỗi.
- **`<gốc_plugin>`** là thư mục gốc của plugin: `${CLAUDE_PLUGIN_ROOT}` khi cài dạng plugin, còn lại là thư mục chứa `skills/` và `commands/` của xưởng. Thay bằng đường thật trước khi chạy. Đường nào có dấu cách thì bọc trong nháy kép.
- **`<trạm>`** là gốc station, tìm theo thứ tự `--station` → `WS_AGENT_WRITING_STUDIO` → `WRITING_STUDIO_DATA` (bí danh cũ, vẫn chạy) → cây trạm chung qua `python "<gốc_plugin>/scripts/station_resolve.py" root` → `workspaces/` trong repo; dòng `data-source` của
  `python "<gốc_plugin>/studio.py" doctor` cho biết bậc nào đang thắng.
- **Chuỗi nối nhau bằng file**, trong `<slug>/` dưới đường do `python "<gốc_plugin>/scripts/station_resolve.py" slot work` trả về
  (chế độ mặc định của xưởng dùng `./workspaces/<slug>/`), không nối bằng trí nhớ hội thoại.
- **Bản giao cho người đọc mặc định là `.docx`**, đặt trong thư mục người dùng đang làm việc — station
  `.writing` là xưởng của agent, không phải chỗ người dùng phải vào lấy bài.

## Không làm gì khác

Lệnh này chỉ in bảng. Không tạo thư mục ca, không đọc bài của người dùng, không chạy trục nào.
