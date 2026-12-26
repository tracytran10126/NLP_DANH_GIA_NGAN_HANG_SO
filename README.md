# Phân tích đánh giá ứng dụng ngân hàng số theo khía cạnh

Dự án cuối kỳ môn Xử lý ngôn ngữ tự nhiên, UEH. Đề tài 5, Nhóm 7. GVHD: Lưu Toàn Định.

Nhóm phân tích 20.357 đánh giá trên Google Play của 5 ứng dụng: ACB, Agribank, MB, Techcombank, Vietcombank. Dữ liệu từ 07/12/2025 đến 07/12/2026.

## Xem dashboard

**https://nlp-nhom7-ngan-hang-so.streamlit.app**

Bấm link là xem được, không cần cài gì. Nếu trang báo ứng dụng đang ngủ thì bấm nút đánh thức rồi chờ một chút.

## Chạy dashboard trên máy

Cần Python 3.13. Tải repo về (**Code > Download ZIP**), giải nén, mở Terminal tại thư mục có file `app.py` rồi chạy:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Trình duyệt tự mở http://localhost:8501. Trên Mac, nếu máy báo không có lệnh `python` thì dùng `python3`.

| Trang | Nội dung |
|---|---|
| Tình hình chung | 5 ngân hàng đang thế nào, có gì cần chú ý |
| So sánh ngân hàng | Mỗi ngân hàng bị phàn nàn nhiều ở đâu |
| Ưu tiên cải thiện | Điểm mạnh, điểm yếu và việc nên làm trước |
| Cảnh báo | Tuần nào phàn nàn tăng bất thường |
| Theo phiên bản | Phàn nàn thay đổi ra sao sau mỗi bản cập nhật |
| Bình luận | Đọc và tìm trong các đánh giá 1–2 sao |
| Trích ý kiến | Gõ câu mới để phân tích, xem kết quả Qwen3 trên 95 câu test |
| Độ tin cậy | Số liệu đáng tin tới đâu, kết quả mô hình |

## Thư mục

```
├── app.py              dashboard Streamlit
├── requirements.txt    thư viện cần cài
├── du_lieu/            kết quả đã tính sẵn, dashboard đọc từ đây
├── notebooks/          code xử lý dữ liệu, huấn luyện và phân tích
└── hinh/               biểu đồ
```

## Notebook

| Phần | Notebook | Việc làm |
|---|---|---|
| Dữ liệu | `lam_sach_25000` | Làm sạch kho 25.000 đánh giá |
| Dữ liệu | `chia_train_val_test` | Chia train, validation, test |
| Yêu cầu 1 đến 6 | `NLP_6yeucau_final` | BERTopic, TF-IDF, TextCNN/BiLSTM, ViSoBERT và SetFit, dự đoán cảm xúc, đánh giá tổng hợp |
| Mở rộng 1 | `tao_file_gan_y_kien` | Tạo file để nhóm tự gán ý kiến |
| Mở rộng 1 | `kiem_tra_y_kien` | Kiểm tra file gán bằng quy tắc |
| Mở rộng 1 | `qwen3_lora_trich_y_kien` | Tinh chỉnh Qwen3 bằng LoRA để trích ý kiến |
| Mở rộng 2 | `theo_doi_phien_ban` | Theo dõi phàn nàn theo phiên bản |
| Mở rộng 2 | `kiem_tra_do_vung_phien_ban` | Kiểm tra lại khi bỏ đánh giá ngắn |
| Mở rộng 2 | `kiem_tra_fisher_khia_canh` | Kiểm tra lại theo khía cạnh bằng kiểm định Fisher |
| Mở rộng 3 | `tao_du_lieu_so_sanh_ngan_hang` | Dữ liệu cho trang So sánh ngân hàng, Bình luận |
| Mở rộng 3 | `tao_du_lieu_dinh_huong_phat_trien` | Dữ liệu cho trang Tình hình chung, Ưu tiên cải thiện, Cảnh báo |
| Mở rộng 3 | `tao_mo_hinh_nhe_cau_moi` | Mô hình nhẹ để phân tích câu mới |

Notebook được viết để chạy trên Google Colab và đọc dữ liệu từ Google Drive của nhóm. Repo không kèm dữ liệu thô, nên muốn chạy lại từ đầu thì cần có các file đầu vào ghi trong từng notebook.

## Kết quả phần mở rộng

**Mở rộng 1, Qwen3-1.7B + LoRA trên 95 câu test**

| Chỉ số | Chưa tinh chỉnh | Có LoRA |
|---|---|---|
| F1 khía cạnh (micro) | 0,36 | 0,69 |
| F1 cặp, khớp gần đúng | 0,14 | 0,49 |
| F1 cặp, khớp y hệt | 0,05 | 0,28 |

Mô hình gốc: [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B). Tham số huấn luyện nằm trong notebook và ở trang Độ tin cậy.

**Mở rộng 2, theo dõi phiên bản**

![Tỉ lệ đánh giá 1–2 sao theo phiên bản của 5 ngân hàng](hinh/phan_nan_theo_phien_ban.png)

Chấm đỏ là phiên bản có tỉ lệ đánh giá 1–2 sao tăng có ý nghĩa so với bản trước: 4 trong 72 lần cập nhật. Khi bỏ các đánh giá 1–2 từ, không còn lần tăng nào được xác nhận (2 lần của Techcombank không đủ dữ liệu để kiểm tra lại). Vì vậy đây chỉ là dấu hiệu cần theo dõi, chưa kết luận được bản cập nhật gây ra phàn nàn.

## Lưu ý

- Khía cạnh của từng đánh giá do mô hình dự đoán nên có sai số.
- Email, số điện thoại, số tài khoản và tên người mà nhóm phát hiện được trong đánh giá đã được che.
