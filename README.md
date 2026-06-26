# FormatWords

**FormatWords** là công cụ web giúp tự động chuẩn hóa đề thi trắc nghiệm từ file **Word (.docx)**, **PDF** hoặc **hình ảnh** sang định dạng Word thống nhất — tiết kiệm thời gian chỉnh tab, font và in đậm thủ công.

Phù hợp cho giáo viên, người biên soạn đề, hoặc bất kỳ ai cần format nhanh đề khảo sát, đề ôn tập, đề thi tiếng Anh/Việt.

---

## Tính năng

- Upload file **.docx**, **.pdf** hoặc **ảnh** (.jpg, .png, .webp…) qua giao diện web
- **OCR** đọc chữ từ ảnh chụp đề thi (tiếng Việt + Anh)
- Tự động xuất file Word (`.docx`) đã được format sẵn
- Nhận diện câu hỏi dạng `Question 12.`, `Câu 1.`, `1.`
- Gom đáp án A/B/C/D (kể cả khi PDF tách rời nhiều dòng) thành một dòng tab chuẩn
- In đậm nhãn câu hỏi và nhãn đáp án **A · B · C · D**
- Hỗ trợ tên file tiếng Việt khi tải xuống

---

## Định dạng xuất ra

| Thành phần | Cài đặt |
|---|---|
| Font | Tahoma, cỡ 11 |
| Line spacing | 1 (Single) |
| Margin | Narrow (1,27 cm) |
| Khổ giấy | A4 |
| In đậm | Số câu / Question / Câu + nhãn A B C D |
| Tab đáp án | A = **0,5"** · B = **2"** · C = **3,5"** · D = **5"** (trên thước Word) |

**Ví dụ kết quả:**

```
Question 12.
    A. grasp    B. gift    C. grips    D. grabs
```

---

## Yêu cầu hệ thống

- Python **3.10+**
- Windows / macOS / Linux
- **[Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki)** (chỉ cần khi dùng tính năng ảnh) — cài thêm gói **Vietnamese** và **English**

---

## Cài đặt

```bash
# Clone repository
git clone https://github.com/sucalb/FormatWords.git
cd FormatWords

# Cài dependencies Python
python -m pip install -r requirements.txt

# (Tuỳ chọn) Cài Tesseract OCR cho tính năng ảnh — Windows:
# Tải tại https://github.com/UB-Mannheim/tesseract/wiki
# Tick Vietnamese + English khi cài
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
2. Chọn tab **Tài liệu** (.docx / .pdf) hoặc **Hình ảnh** (OCR)
3. **Kéo thả** hoặc **bấm chọn** file
4. Bấm **Chuyển đổi & tải xuống**
5. Mở file Word vừa tải (`*_formatted.docx`) bằng Microsoft Word

### Mẹo để kết quả tốt nhất

- File Word nên có câu hỏi dạng `Question 1.`, `Câu 1.` hoặc `1.`
- Đáp án nên có nhãn `A.`, `B.`, `C.`, `D.` (hoặc `A)`, `B)`…)
- Ảnh chụp nên **rõ nét, đủ sáng**, chữ không bị nghiêng hoặc mờ
- PDF scan không có text → dùng tab **Hình ảnh** thay vì PDF
- File `.doc` cũ: mở bằng Word → **Save As → .docx** rồi upload lại

---

## Cấu trúc dự án

```
FormatWords/
├── app/
│   ├── formatter.py   # Logic đọc PDF/Word/ảnh và tạo file chuẩn
│   ├── ocr.py         # OCR đọc chữ từ hình ảnh
│   └── main.py        # API FastAPI (upload / download)
├── static/
│   └── index.html     # Giao diện web
├── requirements.txt
├── run.py             # Khởi chạy server
└── README.md
```

---

## API

| Method | Endpoint | Mô tả |
|---|---|---|
| `GET` | `/` | Giao diện web |
| `POST` | `/api/format` | Upload file, trả về `.docx` đã format |

**Ví dụ với curl:**

```bash
curl -X POST http://127.0.0.1:8000/api/format \
  -F "file=@de-thi.pdf" \
  -o de-thi_formatted.docx
```

---

## Hạn chế

- PDF phức tạp (bảng, hình ảnh, cột) có thể mất bố cục gốc — chỉ giữ nội dung text
- Một số đề đặc biệt (cloze test, matching…) có thể cần chỉnh tay thêm sau khi convert
- Tab đáp án tối ưu cho đáp án ngắn trên cùng một dòng

---

## Giấy phép

Dự án mã nguồn mở — sử dụng tự do cho mục đích giáo dục và cá nhân.

---

## Đóng góp

Mọi góp ý và pull request đều được chào đón tại [github.com/sucalb/FormatWords](https://github.com/sucalb/FormatWords).
