# Chỉ mục câu theo từng bản

Dùng `sentences.json` biết chắc được sinh từ đúng bản đang đọc. Chỉ mục cạnh `draft.md` có thể là
của bản nháp. Nếu chưa rõ chỉ mục thuộc bản nào, nếu thiếu hoặc nếu bản đã đổi, sinh lại từ tệp đang
đọc. Dùng thư mục con chưa tồn tại trong ca. Tách chỉ mục và các tệp kèm theo khỏi bản khác.

```bash
python "<gốc_plugin>/skills/05-forensics/scripts/extract.py" "<tệp-cần-đọc>" --out "<ca>/<thư-mục-chỉ-mục-mới>"
```

Nói rõ khi đã sinh. Khi bàn giao nhận xét, chỉ rõ bản đã đọc và đường dẫn `sentences.json` đã dùng.
Lượt sau đọc lại chỉ mục đó nếu cùng bản. Khi đổi bản, đối chiếu câu theo văn bản hoặc sổ sửa
trước khi chuyển nhận xét. Không dùng ID của bản khác và không tự đếm câu.
