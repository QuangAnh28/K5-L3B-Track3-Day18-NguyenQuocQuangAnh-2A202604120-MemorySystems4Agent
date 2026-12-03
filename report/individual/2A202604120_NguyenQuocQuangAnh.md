# Báo cáo cá nhân · Memory Systems for AI Agent

Nguyễn Quốc Quang Anh · MSSV 2A202604120 · K5, L34, Track 3, Day 18

## Môi trường và cách tái hiện

Windows, Python 3.14.10, chế độ offline. Phiên bản mã và test đã chạy là `7e15ad8651f9f8248692316daadc4cb896c7757e`. [Repo cá nhân](https://github.com/QuangAnh28/K5-L3B-Track3-Day18-NguyenQuocQuangAnh-2A202604120-MemorySystems4Agent)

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
- **Qua phiên.** Advanced trích các thuộc tính từ lời khẳng định tiếng Việt bằng `accepted_updates`, ghi mỗi trường một dòng Markdown và đọc lại từ đĩa ở lượt sau. Tên hay nơi ở mới thay giá trị cũ. Yêu cầu về giọng văn hoặc định dạng có thể bổ sung cho nhau nên giữ tối đa bốn chỉ dẫn gần nhất. Câu hỏi và câu đùa được lọc trước khi cập nhật. ID đơn giản dùng tên thư mục dễ đọc, ID đặc biệt dùng tên thư mục tạo từ hàm băm hoặc bị từ chối. Đường dẫn cuối phải nằm trong thư mục hồ sơ.
- **Trong luồng dài.** `CompactMemoryManager.append` cộng kích thước summary và các tin. Khi vượt ngưỡng và có tin cũ để nén, manager giữ nguyên phần gần nhất, gộp fact vào summary trước và giữ tối đa sáu ghi chú ngắn. Mỗi lần nén thật tăng bộ đếm của thread. Khi trả lời, hồ sơ người dùng được ưu tiên để một summary cũ không khôi phục fact đã đính chính.

## Benchmark

Mỗi agent bắt đầu mỗi bộ dữ liệu bằng thư mục tạm mới. Sau mỗi hội thoại, runner hỏi ngay từng câu recall trong một thread trống riêng. Hồ sơ được giữ giữa các hội thoại cùng bộ. Hai lần chạy độc lập cho bảng giống nhau từng dòng. [Log benchmark](../../lab/results/benchmark.txt)

### Standard · 10 hội thoại, 101 lượt dạy, 14 câu hỏi lại

| Agent | Token hội thoại | Token prompt | Recall | Quality /5 | Hồ sơ tăng (byte) | Số lần nén |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2338 | 10838 | 0.000 | 0.000 | 0 | 0 |
| Advanced | 2563 | 21280 | 1.000 | 5.000 | 525 | 0 |

### Long-context stress · 1 hội thoại, 16 lượt dạy, 3 câu hỏi lại

| Agent | Token hội thoại | Token prompt | Recall | Quality /5 | Hồ sơ tăng (byte) | Số lần nén |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2520 | 21397 | 0.000 | 0.000 | 0 | 0 |
| Advanced | 2659 | 9109 | 1.000 | 5.000 | 493 | 9 |

### Cách tính và diễn giải

Mỗi đoạn văn bản có số token ước lượng bằng số ký tự sau khi bỏ khoảng trắng hai đầu chia bốn, làm tròn lên. Token hội thoại cộng lời user và phản hồi mỗi lượt một lần. Token prompt cộng lịch sử thực sự đưa vào từng lượt, gồm cả hồ sơ và summary nếu có. Tin user hiện tại đã nằm trong lịch sử. Tất cả bộ đếm gồm cả thread recall. Dung lượng tăng là chênh lệch tổng số byte các file hồ sơ trước và sau suite.

Chuẩn hóa NFC và casefold trước khi tìm chuỗi đáp án. Recall từng câu bằng 1 khi đủ mọi chuỗi, 0,5 khi khớp một phần, 0 khi không khớp. Quality bằng 5 nhân số chuỗi khớp chia số chuỗi kỳ vọng. Danh sách rỗng cho 0 ở cả hai phép đo. Điểm bảng là trung bình theo câu. Chỉ bộ chấm đọc đáp án.

Ở Standard, Advanced xử lý thêm 10.442 token prompt vì mỗi lượt đọc lại hồ sơ, còn lịch sử từng thread đủ ngắn để chưa cần nén. Ở Stress, Advanced ghi thêm 493 byte và nén 9 lần. Tổng prompt giảm 12.288 token (57,4%) dù token hội thoại tăng 139. Chi phí đọc lại lịch sử ở mỗi lượt giải thích vì sao hai chỉ số token biến động khác nhau.

## Kiểm thử và giới hạn

Toàn bộ 65 test đạt, gồm 27 autograder, 20 test hạ tầng và 18 ca kiểm thử cá nhân. Bốn test cốt lõi lần lượt kiểm tra sửa đúng một lần trong file (và tách hai ID khác hoa/thường), bảo toàn tên và hai tin gần nhất qua nhiều lần nén, nhớ đính chính Kon Tum → Cao Bằng sau khi tạo instance mới, và so sánh prompt trên cùng 20 tin dài. Phép thử cuối đối chiếu cả Baseline lẫn Advanced với ngưỡng nén rất cao để tách hiệu ứng của thao tác nén. [Log autograder](../../lab/results/pytest-core.txt) · [Log test cá nhân](../../lab/results/pytest-student.txt)

Ở lần chạy đầu, yêu cầu nhắc lại nằm giữa câu bị coi là lời kể, còn yêu cầu bổ sung định dạng bullet ghi đè sở thích ngắn gọn. Sau khi nhận diện lời yêu cầu giữa câu và gộp các chỉ dẫn trình bày, recall Standard tăng từ 0,893 lên 1,000 và Stress từ 0,667 lên 1,000.

Điểm tuyệt đối chỉ phản ánh 17 câu hỏi mẫu. Một câu chứa cả fact sai và đúng vẫn có thể khớp đủ chuỗi. Test đính chính kiểm tra thêm sự vắng mặt của giá trị cũ. Regex có thể hiểu sai phủ định hoặc bỏ sót cách diễn đạt mới, các chỉ dẫn style tích lũy có thể mâu thuẫn, và summary bị giới hạn độ dài có thể mất chi tiết tin tức. Estimator mô phỏng mức xử lý ngữ cảnh, không đo hóa đơn hay chất lượng của một LLM thật.

## Sửa lỗi và kiểm chứng phần mở rộng

Hồ sơ có thể chứa cả CRLF và LF. Test C2 so khớp cả chuỗi đọc lại lẫn byte trên đĩa sau khi sửa. Với C3, khi đặt `keep_messages=0`, agent dùng nguyên câu hỏi ở lượt hiện tại đúng một lần và nén hết phần recent khi vượt ngưỡng. Với C6, các ca ngoài dataset kiểm tra câu đính chính lược chủ ngữ, câu nhờ nhớ lại hai địa danh và chuyến thăm có thời hạn. Sau khi khởi tạo lại, agent chỉ trả về nơi ở được xác nhận gần nhất.

**C3 và C6.** Test hồi quy ép tin nhắn của assistant chứa mã đơn hàng QK42 rời khỏi phần recent. Mã vẫn nằm trong summary sau khi nén. Test thứ hai dạy nơi ở Huế và nghề giáo viên rồi đưa vào chuyến họp tại Hà Nội và câu nói đùa về nghề bác sĩ. Instance mới vẫn trả lời Huế và giáo viên, cả hai giá trị gây nhiễu đều vắng mặt. [Log test cá nhân](../../lab/results/pytest-student.txt)

**B1 · Ngưỡng tin cậy.** Câu khẳng định được gán 1,0 và câu thể hiện phỏng đoán hoặc dự định được gán 0,4. Đây là quy tắc theo ngôn từ. Hai lần chạy đều bắt đầu với “Tôi sống ở Huế”, sau đó nhận “Tôi có thể chuyển đến Lào Cai”. Khi ngưỡng là 0,3, agent tạo lại đọc Lào Cai. Tại ngưỡng mặc định 0,7, hồ sơ vẫn ghi Huế. Ngưỡng cao tránh lưu nhầm dự định thành sự thật nhưng có thể bỏ sót lời xác nhận diễn đạt dè dặt. Đặt ngưỡng bằng biến môi trường `PROFILE_CONFIDENCE_THRESHOLD`. [Log B1 và B2](../../lab/results/bonus-offline.txt)

**B2 · Hết hạn sở thích.** Đặt `LAB_PREFERENCE_TTL_DAYS=7` để sở thích hết hiệu lực ở lần truy cập đầu tiên sau bảy ngày kể từ lần xác nhận gần nhất. Giá trị 0 tắt cơ chế, là mặc định cho benchmark core. Trong hồ sơ, thời điểm được lưu cùng thuộc tính và được loại khỏi nội dung đưa vào prompt. Đồng hồ giả lập trong test cho kết quả ở ngày 8: tắt decay thì vẫn nhớ trà sen; bật bảy ngày thì quên; bật bảy ngày và xác nhận lại ở ngày 5 thì nhớ. Cả ba lần vẫn nhớ tên An sau khi khởi tạo lại. Cơ chế này giảm sở thích lỗi thời nhưng có thể làm quên một sở thích còn đúng mà người dùng ít nhắc. Lịch sử trong thread riêng vẫn có thể chứa lời đã nói trước đó. Tái hiện cả hai phép thử bằng `python lab/tools/test_lab.py lab/tests/student -k bonus -q -s`.

**B3 · Model thật trên CPU.** Dùng provider `custom`, llama.cpp bản b12774, Qwen2.5-0.5B-Instruct bản Q4_K_M và langchain-openai 1.8.5. Cả bốn nhánh cùng học tên giả Mina rồi trả lời ở một instance và thread mới. [Model của Qwen](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) · [Bản phát hành llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12774)

| Chế độ | Agent | Điểm recall | Input token do provider báo, lượt học + hỏi |
|---|---|---:|---|
| Offline | Baseline | 0 | Không gọi provider |
| Offline | Advanced | 1 | Không gọi provider |
| Live | Baseline | 0 | 35 + 39 |
| Live | Advanced | 1 | 53 + 57 |

Model thật đọc được tên trong hồ sơ Advanced. Câu “My name is Mina.” chứa tên đúng nhưng dùng ngôi thứ nhất, minh họa giới hạn của điểm so khớp chuỗi. Baseline trả lời về bản thân model. Advanced dùng thêm 36 input token trên hai lượt. Máy chạy CPU cục bộ, phí API bằng 0; vẫn tiêu tốn bộ nhớ, thời gian CPU và dung lượng tải model. Đây là một hội thoại giả lập, chưa đủ để suy rộng sang truy vấn khác hoặc so tốc độ hai agent. [Log B3](../../lab/results/bonus-live.txt)

Để tái hiện B3, cài `langchain-openai==1.8.5` trong venv riêng. Chạy lệnh server sau ở thư mục có model và binary, rồi chạy các lệnh Python từ root repo ở PowerShell thứ hai, dùng Python của venv live. Tệp model gốc có SHA-256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.

```powershell
.\llama-server.exe -m qwen2.5-0.5b-instruct-q4_k_m.gguf --alias qwen2.5-0.5b-instruct --host 127.0.0.1 --port 18473 -c 2048 -t 4 -n 64
```

```powershell
$env:LLM_PROVIDER = "custom"
$env:LLM_MODEL = "qwen2.5-0.5b-instruct"
$env:CUSTOM_BASE_URL = "http://127.0.0.1:18473/v1"
$env:LAB_FORCE_OFFLINE = "0"
python lab/src/benchmark.py --live-example
```

## Tự đánh giá và nguồn

Tự đánh giá theo bằng chứng trên: C1 5/5, C2 10/10, C3 15/15, C4 10/10, C5 15/15, C6 10/10, C7 10/10, C8 10/10, C9 5/5, C10 10/10. Tổng đề xuất 100/100, chờ coach đánh giá code, báo cáo và phần giải thích cá nhân. Bonus đề xuất 10/10, gồm B1 3/3, B2 3/3 và B3 4/4 theo các phép đối chứng ở mục trên.

OpenAI Codex đã đọc scaffold, triển khai mã và test cá nhân, chạy kiểm thử, phân tích lỗi recall và soạn báo cáo từ log thực tế. Các bước kiểm chứng nêu trên do Codex thực hiện trên máy của sinh viên. Nguồn thiết kế và tiêu chí là [hợp đồng của lab](../../docs/contracts.md), [hướng dẫn](../../docs/student_guide.md) và [rubric](../../docs/RUBRIC.md).
