# Báo cáo cá nhân · Memory Systems for AI Agent

Nguyễn Quốc Quang Anh · MSSV 2A202604120 · K5, L34, Track 3, Day 18

## Môi trường và cách tái hiện

Windows, Python 3.14.10, chế độ offline. Phiên bản mã và test đã chạy là `6ac1b1fbef89df91f33d9490f5694f27ccd7334d`. [Repo cá nhân](https://github.com/QuangAnh28/K5-L3B-Track3-Day18-NguyenQuocQuangAnh-2A202604120-MemorySystems4Agent)

Chạy từ thư mục gốc với cấu hình mặc định (ngưỡng nén 600 token, giữ 4 tin gần nhất).

```powershell
python -m pip install -r lab/config/requirements.txt
python lab/tools/check_frozen.py
python lab/tools/test_lab.py lab/tests/autograder -q
python lab/tools/test_lab.py lab/tests/student -q
python lab/tools/test_lab.py -q
python lab/src/benchmark.py
```

## Thiết kế bộ nhớ

- **Trong phiên.** Baseline giữ các tin user/assistant theo cặp user và thread. Khi được hỏi, agent tìm các thuộc tính trong những lời người dùng đã nói. Mở thread mới thì danh sách này rỗng.
- **Qua phiên.** Advanced trích các thuộc tính từ lời khẳng định tiếng Việt bằng `extract_profile_updates`, ghi mỗi trường một dòng Markdown và đọc lại từ đĩa ở lượt sau. Tên hay nơi ở mới thay giá trị cũ. Yêu cầu về giọng văn hoặc định dạng có thể bổ sung cho nhau nên giữ tối đa bốn chỉ dẫn gần nhất. Câu hỏi và câu đùa được lọc trước khi cập nhật. ID đơn giản dùng tên thư mục dễ đọc, ID đặc biệt được mã hóa bằng hàm băm hoặc bị từ chối. Đường dẫn cuối phải nằm trong thư mục hồ sơ.
- **Trong luồng dài.** `CompactMemoryManager.append` cộng kích thước summary và các tin. Khi vượt ngưỡng và có tin cũ để nén, manager giữ nguyên phần gần nhất, gộp fact vào summary trước và giữ tối đa sáu ghi chú ngắn. Mỗi lần nén thật tăng bộ đếm của thread. Khi trả lời, hồ sơ người dùng được ưu tiên để một summary cũ không khôi phục fact đã đính chính.

## Benchmark

Mỗi agent bắt đầu mỗi bộ dữ liệu bằng thư mục tạm mới. Sau mỗi hội thoại, runner hỏi ngay từng câu recall trong một thread trống riêng. Hồ sơ được giữ giữa các hội thoại cùng bộ. Hai lần chạy độc lập cho bảng giống nhau từng dòng. [Log benchmark](../../lab/results/benchmark.txt)

### Standard · 10 hội thoại, 101 lượt dạy, 14 câu hỏi lại

| Agent | Token hội thoại | Token prompt | Recall | Quality /5 | Hồ sơ tăng (byte) | Số lần nén |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2338 | 10838 | 0.000 | 0.000 | 0 | 0 |
| Advanced | 2551 | 20981 | 1.000 | 5.000 | 490 | 0 |

### Long-context stress · 1 hội thoại, 16 lượt dạy, 3 câu hỏi lại

| Agent | Token hội thoại | Token prompt | Recall | Quality /5 | Hồ sơ tăng (byte) | Số lần nén |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2498 | 21199 | 0.000 | 0.000 | 0 | 0 |
| Advanced | 2637 | 8986 | 1.000 | 5.000 | 493 | 7 |

### Cách tính và diễn giải

Mỗi đoạn văn bản có số token ước lượng bằng số ký tự sau khi bỏ khoảng trắng hai đầu chia bốn, làm tròn lên. Token hội thoại cộng lời user và phản hồi mỗi lượt một lần. Token prompt cộng lịch sử thực sự đưa vào từng lượt, gồm cả hồ sơ và summary nếu có. Tin user hiện tại đã nằm trong lịch sử. Tất cả bộ đếm gồm cả thread recall. Dung lượng tăng là chênh lệch tổng số byte các file hồ sơ trước và sau suite.

Chuẩn hóa NFC và casefold trước khi tìm chuỗi đáp án. Recall từng câu bằng 1 khi đủ mọi chuỗi, 0,5 khi khớp một phần, 0 khi không khớp. Quality bằng 5 nhân số chuỗi khớp chia số chuỗi kỳ vọng. Danh sách rỗng cho 0 ở cả hai phép đo. Điểm bảng là trung bình theo câu. Chỉ bộ chấm đọc đáp án.

Ở Standard, Advanced xử lý thêm 10.143 token prompt: mỗi lượt đọc lại hồ sơ, còn lịch sử từng thread đủ ngắn để chưa cần nén. Ở Stress, Advanced ghi thêm 493 byte và nén 7 lần. Tổng prompt giảm 12.213 token (57,6%) dù token hội thoại tăng 139. Chi phí đọc lại lịch sử ở mỗi lượt giải thích vì sao hai chỉ số token biến động khác nhau.

## Kiểm thử và giới hạn

Autograder đạt 27/27, bốn test cá nhân đạt 4/4. Test cá nhân lần lượt kiểm tra sửa đúng một lần trong file (và tách hai ID khác hoa/thường), bảo toàn tên và hai tin gần nhất qua nhiều lần nén, nhớ đính chính Kon Tum → Cao Bằng sau khi tạo instance mới, và so sánh prompt trên cùng 20 tin dài. Phép thử cuối đối chiếu cả Baseline lẫn Advanced với ngưỡng nén rất cao để tách hiệu ứng của thao tác nén. [Log autograder](../../lab/results/pytest-core.txt) · [Log test cá nhân](../../lab/results/pytest-student.txt)

Ở lần chạy đầu, yêu cầu nhắc lại nằm giữa câu bị coi là lời kể, còn yêu cầu bổ sung định dạng bullet ghi đè sở thích ngắn gọn. Sau khi nhận diện lời yêu cầu giữa câu và gộp các chỉ dẫn trình bày, recall Standard tăng từ 0,893 lên 1,000 và Stress từ 0,667 lên 1,000.

Điểm tuyệt đối chỉ phản ánh 17 câu hỏi mẫu. Một câu chứa cả fact sai và đúng vẫn có thể khớp đủ chuỗi. Test đính chính kiểm tra thêm sự vắng mặt của giá trị cũ. Regex có thể hiểu sai phủ định hoặc bỏ sót cách diễn đạt mới, các chỉ dẫn style tích lũy có thể mâu thuẫn, và summary bị giới hạn độ dài có thể mất chi tiết tin tức. Estimator mô phỏng mức xử lý ngữ cảnh, không đo hóa đơn hay chất lượng của một LLM thật.

## Tự đánh giá và nguồn

Tự đánh giá theo bằng chứng trên: C1 5/5, C2 10/10, C3 15/15, C4 10/10, C5 15/15, C6 10/10, C7 10/10, C8 10/10, C9 5/5, C10 10/10. Tổng đề xuất 100/100, chờ coach đánh giá code, báo cáo và phần giải thích cá nhân. B1, B2, B3 đều 0 điểm; bonus 0/10.

OpenAI Codex đã đọc scaffold, triển khai mã và test cá nhân, chạy kiểm thử, phân tích lỗi recall và soạn báo cáo từ log thực tế. Các bước kiểm chứng nêu trên do Codex thực hiện trên máy của sinh viên. Nguồn thiết kế và tiêu chí là [hợp đồng của lab](../../docs/contracts.md), [hướng dẫn](../../docs/student_guide.md) và [rubric](../../docs/RUBRIC.md).
