# FormatWords

**FormatWords** là công cụ web giúp tự động chuẩn hóa đề thi trắc nghiệm từ file **Word (.docx)**, **PDF** hoặc **hình ảnh** sang định dạng Word thống nhất — tiết kiệm thời gian chỉnh tab, font và in đậm thủ công.

Khác với các công cụ convert "một chiều", FormatWords cho bạn **soát và sửa nội dung máy đọc được ngay trên web** trước khi xuất file, nên lỗi OCR hay lỗi nhận diện câu hỏi được phát hiện trước chứ không phải sau khi mở Word.

Phù hợp cho giáo viên, người biên soạn đề, hoặc bất kỳ ai cần format nhanh đề khảo sát, đề ôn tập, đề thi tiếng Anh/Việt.

---

## Tính năng

**Đọc file**

- Upload **.docx**, **.pdf** hoặc ảnh (.jpg, .png, .webp…) qua giao diện web
- **Giữ định dạng gốc**: đậm / nghiêng / **gạch chân** trong file nguồn được mang sang file kết quả — quan trọng với câu phát âm, trọng âm tiếng Anh
- Đọc cả nội dung nằm trong **bảng** của file Word
- **PDF scan tự động chuyển sang OCR** — không cần chụp lại ảnh
- **OCR** đọc chữ tiếng Việt + Anh, có tiền xử lý ảnh (khử màu, tăng tương phản, phóng to ảnh nhỏ)
- Nhận diện câu hỏi dạng `Question 12.`, `Câu 1.`, `1.`
- Gom đáp án A/B/C/D (kể cả khi PDF tách rời nhiều dòng) thành một dòng tab chuẩn
- Tự phát hiện **đáp án đúng** nếu file gốc có in đậm hoặc gạch chân một phương án

**Soát & sửa trước khi xuất**

- Bảng tổng kết: số câu đọc được, câu thiếu đáp án, câu đã có đáp án đúng
- Cảnh báo từng câu (thiếu đáp án, nhãn trùng, đáp án rỗng, dòng đáp án lạc)
- Sửa trực tiếp nội dung câu hỏi và đáp án, thêm/xóa đáp án, xóa câu, đổi dòng văn bản thành câu hỏi
- Bộ lọc "chỉ hiện chỗ cần soát"
- Xem trước kết quả theo đúng thông số đã chọn, hoặc xem lại **bản gốc đọc được**

**Xuất file**

- File Word `.docx` đã format
- **Bộ mã đề trộn sẵn** (.zip): trộn thứ tự câu và thứ tự đáp án, kèm **bảng đáp án chung** cho mọi mã đề
- **Bảng đáp án** chèn cuối đề
- **Format hàng loạt**: chọn nhiều file, nhận về .zip kèm báo cáo từng file
- Hỗ trợ tên file tiếng Việt khi tải xuống

---

## Tùy chọn định dạng

| Nhóm | Tùy chọn |
|---|---|
| Trang giấy | Khổ A4 / A5 / Letter / Legal · hướng dọc–ngang · lề **trên, dưới, trái, phải** riêng biệt · preset lề Narrow/Moderate/Normal |
| Chữ | Font (8 lựa chọn) · cỡ chữ 6–36 pt |
| Đoạn văn | Giãn dòng · cách trên / cách dưới · khoảng cách giữa các câu · **căn lề riêng cho câu hỏi, đáp án, đoạn văn** (trái / giữa / phải / đều hai bên) · thụt dòng đầu · thụt lề câu hỏi và đáp án |
| Đáp án | Số cột **tự động theo độ dài** hoặc 1 / 2 / 3 / 4 cột · vị trí tab A B C D (kéo trực tiếp trên thước) · kiểu nhãn `A.` `A)` `(A)` · in đậm nhãn |
| Câu hỏi | Nhãn giữ nguyên / `Question 1.` / `Câu 1.` / `1.` · đánh số lại liên tục · số bắt đầu · in đậm nhãn và/hoặc nội dung |
| Nội dung | Giữ định dạng gốc · tô đậm đáp án đúng · kèm bảng đáp án |
| Đầu/chân trang | Chữ đầu trang · chữ chân trang · mã đề · số trang `Trang x/y` |
| Trộn đề | Số mã đề (1–20) · mã bắt đầu · trộn câu · trộn đáp án |

Toàn bộ thông số được **lưu lại trong trình duyệt**, có thể **lưu thành mẫu**, **xuất / nhập file JSON** để dùng chung trong tổ bộ môn.

**Mặc định** (giữ nguyên như bản cũ): Tahoma 11 · giãn dòng 1 · lề 1,27 cm · A4 · tab A = 0,5" · B = 2" · C = 3,5" · D = 5".

**Ví dụ kết quả:**

```
Question 12. She has been working here ______ 2010.
    A. since    B. for    C. from    D. in
```

---

## Yêu cầu hệ thống

- Python **3.9+**
- Windows / macOS / Linux
- **[Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki)** — chỉ cần khi dùng ảnh hoặc PDF scan; cài thêm gói **Vietnamese** và **English**

Giao diện tự kiểm tra Tesseract và báo ngay khi bạn chuyển sang tab **Hình ảnh**, thay vì để bạn upload xong mới báo lỗi.

---

## Cài đặt

```bash
git clone https://github.com/sucalb/FormatWords.git
cd FormatWords
python -m pip install -r requirements.txt
```

Cài Tesseract (tùy chọn, cho ảnh và PDF scan):

```bash
# macOS
brew install tesseract tesseract-lang

# Ubuntu / Debian
sudo apt install tesseract-ocr tesseract-ocr-vie

# Windows: tải tại https://github.com/UB-Mannheim/tesseract/wiki
# (tick Vietnamese + English khi cài)
```

---

## Chạy ứng dụng

```bash
python run.py
```

Hoặc:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Mở trình duyệt tại: **http://127.0.0.1:8000**

---

## Hướng dẫn sử dụng

1. Mở trang web FormatWords
2. Chọn tab **Tài liệu**, **Hình ảnh (OCR)** hoặc **Nhiều file**
3. **Kéo thả** hoặc bấm chọn file — hoặc bấm **Tải đề mẫu để thử** nếu chưa có file
4. Bấm **Đọc & kiểm tra**
5. Soát lại phần **Soát & chỉnh nội dung**: sửa chỗ máy đọc sai, đánh dấu đáp án đúng nếu cần
6. Chỉnh **Thông số định dạng** — xem trước cập nhật ngay
7. Bấm **Tải file Word đã format**, hoặc **Tải bộ mã đề (.zip)** nếu cần trộn đề

> Muốn nhanh: bấm **Tải nhanh** để bỏ qua bước soát và tải file ngay.

### Mẹo để kết quả tốt nhất

- File Word nên có câu hỏi dạng `Question 1.`, `Câu 1.` hoặc `1.`
- Đáp án nên có nhãn `A.`, `B.`, `C.`, `D.` (hoặc `A)`, `(A)`…)
- Ảnh chụp nên **rõ nét, đủ sáng**, chữ không bị nghiêng hoặc mờ
- Muốn có bảng đáp án: đánh dấu đáp án đúng ở bước soát (hoặc in đậm sẵn trong file gốc)
- File `.doc` cũ: mở bằng Word → **Save As → .docx** rồi upload lại
- Sửa một dòng ở bước soát sẽ làm dòng đó mất định dạng gốc (đậm/nghiêng/gạch chân); dòng không đụng tới thì vẫn giữ nguyên

---

## Cấu trúc dự án

```
FormatWords/
├── app/
│   ├── richtext.py   # Span text giữ đậm/nghiêng/gạch chân xuyên suốt pipeline
│   ├── extract.py    # Đọc .docx / .pdf / ảnh → các dòng có định dạng
│   ├── ocr.py        # OCR + tiền xử lý ảnh + health-check Tesseract
│   ├── parser.py     # Nhận diện câu hỏi, đáp án, đáp án đúng, cảnh báo
│   ├── formatter.py  # Dựng file Word: trang, tab, cột, header/footer, bảng đáp án
│   ├── exam.py       # Trộn mã đề + bảng đáp án chung
│   ├── settings.py   # Toàn bộ tùy chọn định dạng (có kiểm tra giá trị)
│   ├── sample.py     # Đề mẫu để dùng thử
│   └── main.py       # API FastAPI
├── static/
│   └── index.html    # Giao diện web
├── requirements.txt
├── run.py
└── README.md
```

---

## API

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/` | Giao diện web |
| `GET` | `/api/capabilities` | Trạng thái OCR, danh sách font, giới hạn upload, thông số mặc định |
| `GET` | `/api/sample` | Tải đề mẫu `.docx` |
| `POST` | `/api/parse` | Đọc file → JSON câu hỏi + cảnh báo (không tạo file) |
| `POST` | `/api/format` | Upload file → trả `.docx` đã format (một bước) |
| `POST` | `/api/export` | Xuất `.docx` từ JSON câu hỏi đã sửa |
| `POST` | `/api/variants` | Xuất `.zip` gồm nhiều mã đề trộn + bảng đáp án |
| `POST` | `/api/batch` | Format nhiều file → `.zip` kèm `_bao-cao.json` |

Giới hạn: **25 MB / file**, **20 file / lần** batch.

**Ví dụ với curl:**

```bash
curl -X POST http://127.0.0.1:8000/api/format \
  -F "file=@de-thi.pdf" \
  -F 'settings={"font_name":"Times New Roman","font_size_pt":13,"answer_columns":2,"show_page_numbers":true}' \
  -o de-thi_formatted.docx
```

Trường `settings` là JSON, mọi khóa đều tùy chọn — bỏ trống thì dùng mặc định. Danh sách khóa đầy đủ xem `GET /api/capabilities` (mục `defaults`).

---

## Hạn chế

- PDF phức tạp (bảng, hình ảnh, nhiều cột) có thể mất bố cục gốc — chỉ giữ nội dung text và định dạng đậm/nghiêng
- Gạch chân trong PDF không đọc được (giới hạn của định dạng PDF); trong `.docx` thì giữ đầy đủ
- Một số đề đặc biệt (cloze test, matching…) vẫn cần chỉnh tay sau khi convert
- Chỉ hỗ trợ 4 phương án A–D khi tự nhận diện; thêm E/F được nhưng phải thêm tay ở bước soát
- Chưa xuất trực tiếp ra PDF (cần LibreOffice hoặc Word để convert từ `.docx`)

---

## Giấy phép

Dự án mã nguồn mở — sử dụng tự do cho mục đích giáo dục và cá nhân.

---

## Đóng góp

Mọi góp ý và pull request đều được chào đón tại [github.com/sucalb/FormatWords](https://github.com/sucalb/FormatWords).
