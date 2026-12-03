# Báo cáo cá nhân — Day18 Track3: Memory Systems for AI Agent

## Thông tin và cách tái hiện

- **Họ và tên:** Nguyễn Quốc Quang Anh
- **MSSV:** 2A202604120
- **Link repo và commit code đã chạy:** `33415eece7a96bbceb8d05256acb471f39b37e94`. [Repo cá nhân](https://github.com/QuangAnh28/K5-L3B-Track3-Day18-NguyenQuocQuangAnh-2A202604120-MemorySystems4Agent)
- **Python, hệ điều hành, lệnh cài đặt và chạy:** Python 3.14.10, Windows. Chạy các lệnh dưới đây từ thư mục gốc của repo trong môi trường Python của lab. Benchmark mặc định chạy offline.

```powershell
python -m pip install -r lab/config/requirements.txt
python lab/tools/check_frozen.py
python lab/tools/test_lab.py lab/tests/autograder -q
python lab/tools/test_lab.py lab/tests/student -q
python lab/tools/test_lab.py -q
python lab/src/benchmark.py
python lab/src/benchmark.py
```

## Thiết kế CP1–CP3

**CP1 · Lưu hồ sơ và nén lịch sử.** `UserProfileStore` lưu mỗi người dùng vào một tệp `User.md`, mỗi dòng có dạng `- Tên trường: giá trị`. Hàm `path_for` từ chối ID chứa dấu phân cách đường dẫn, dùng hàm băm cho ID cần chuẩn hóa và kiểm tra đường dẫn cuối vẫn nằm trong thư mục hồ sơ. Hàm `edit_text` thay đúng lần xuất hiện đầu tiên, giữ nguyên các ký tự xuống dòng còn lại. Hai agent dùng chung `estimate_tokens`: bỏ khoảng trắng hai đầu, lấy số ký tự chia bốn rồi làm tròn lên. [Mã lưu trữ và ước lượng token](../../lab/src/memory_store.py)

Mỗi thread có lịch sử gần, bản tóm tắt và bộ đếm số lần nén riêng. Với cấu hình mặc định, khi tổng ước lượng của lịch sử và bản tóm tắt vượt 600 token, `CompactMemoryManager.append` giữ nguyên tối đa bốn tin mới nhất. Hàm `summarize_messages` gộp thông tin cũ vào bản tóm tắt trước đó và giữ tối đa sáu ghi chú ngắn.

**CP2 · Baseline.** `BaselineAgent.reply` dùng cặp ID người dùng và ID thread để lấy lịch sử trong RAM. Agent có thể trả lời tên người dùng ngay trong thread đã được giới thiệu. Khi mở thread mới, lịch sử bắt đầu rỗng. [Mã Baseline](../../lab/src/agent_baseline.py)

**CP3 · Advanced.** `accepted_updates` trích thông tin từ lời khẳng định. Khi người dùng đính chính nơi ở, giá trị mới thay giá trị cũ. Câu hỏi nhắc lại, câu đùa và địa điểm đi họp được lọc trước khi ghi. Ở mỗi lượt, Advanced kết hợp hồ sơ, bản tóm tắt và lịch sử gần. Khi tạo lại agent với cùng thư mục dữ liệu, agent đọc được hồ sơ đã ghi cho đúng người dùng. [Mã Advanced](../../lab/src/agent_advanced.py)

## Hai bảng benchmark CP4

**Standard · 10 hội thoại, 101 lượt dạy, 14 câu hỏi lại**

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 2341 | 10865 | 0.000 | 0.000 | 0 | 0 |
| Advanced | 2566 | 21307 | 1.000 | 5.000 | 525 | 0 |

**Long-context stress · 1 hội thoại, 16 lượt dạy, 3 câu hỏi lại**

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 2557 | 21656 | 0.000 | 0.000 | 0 | 0 |
| Advanced | 2696 | 9126 | 1.000 | 5.000 | 493 | 11 |

Hai agent nhận cùng hội thoại theo cùng thứ tự. Mỗi cặp agent và bộ dữ liệu bắt đầu với thư mục tạm mới. Sau từng hội thoại, mỗi câu hỏi lại dùng một thread mới. Hai lần chạy độc lập cho kết quả giống nhau từng dòng. [Log hai bảng](../../lab/results/benchmark.txt)

- **Agent tokens only** cộng token của lời người dùng và phản hồi đúng một lần mỗi lượt. **Prompt tokens processed** cộng toàn bộ ngữ cảnh đưa vào từng lượt, gồm cả tin hiện tại đúng một lần. Lịch sử được đọc lại ở lượt sau sẽ được tính tiếp.
- **Cross-session recall** chuẩn hóa câu trả lời và chuỗi kỳ vọng bằng Unicode NFC và `casefold()`. Một câu được 1 điểm nếu khớp đủ, 0,5 nếu khớp một phần và 0 nếu không khớp. **Response quality** bằng `5 × số chuỗi khớp / số chuỗi kỳ vọng`. Khi danh sách kỳ vọng rỗng, cả hai chỉ số bằng 0. Hai cột trong bảng là điểm trung bình trên các câu hỏi lại.
- **Memory growth (bytes)** là tổng dung lượng hồ sơ của các người dùng sau phép đo trừ dung lượng ban đầu. **Compactions** cộng số lần nén trên tất cả thread. Cả lượt dạy và lượt hỏi lại đều góp vào các bộ đếm token và số lần nén. [Mã benchmark](../../lab/src/benchmark.py)

## Phân tích và test CP5

Ở Standard, Advanced nhớ đủ thông tin cho 14/14 câu hỏi lại, đổi lại phải đọc hồ sơ ở từng lượt. Các thread ngắn chưa cần nén nên Advanced xử lý thêm **10.442 token prompt** và hồ sơ tăng **525 byte**. Ở Stress, lịch sử dài làm Baseline phải đọc lại nhiều nội dung hơn. Sau 11 lần nén, Advanced dùng **9.126** token prompt so với **21.656** của Baseline, giảm **57,9%**. Hồ sơ tăng **493 byte** và agent vẫn nhớ đủ dữ kiện cho cả ba câu hỏi lại.

**Bốn test cá nhân cốt lõi** kiểm tra các hành vi sau. [Mã kiểm thử](../../lab/tests/student/test_agents.py)

1. Ghi và đọc lại `User.md`, sửa lần xuất hiện đầu tiên và kiểm tra hai ID khác hoa/thường có hồ sơ riêng.
2. Ép nén nhiều lần, kiểm tra tên đã nói từ đầu còn trong bản tóm tắt và hai tin gần nhất vẫn đúng nội dung, thứ tự.
3. Dạy nơi ở Kon Tum rồi đính chính sang Cao Bằng. Khởi tạo lại Advanced và hỏi trong thread mới để kiểm tra câu trả lời chứa Cao Bằng, loại được Kon Tum và tách biệt người dùng khác.
4. Cho các agent nhận cùng 20 tin dài. So sánh Advanced với Baseline và với chính Advanced khi tăng ngưỡng đủ cao để tránh nén.

**Lỗi tìm được ngoài dataset.** Với câu “Mình không còn sống ở Huế nữa, giờ sống ở Đà Lạt”, bản trước vẫn giữ Huế vì vế sau lược chủ ngữ. Hàm `residence_update` được sửa để xét từng vế và nhận diện nơi ở mới. Test tạo lại agent rồi kiểm tra câu trả lời chỉ ghi Đà Lạt. Chín ca bổ sung kiểm tra câu hỏi thiếu dấu hỏi, nơi ở cũ, chuyến đi có mục đích, chuyển nhà và câu có cả nơi ở lẫn địa điểm tạm thời. Sau khi tạo lại agent, chuyến đi hội thảo tại Hà Nội giữ nguyên hồ sơ Huế, còn lời xác nhận chuyển đến Đà Lạt cập nhật đúng địa chỉ mới. Các ca khác kiểm tra chuyến gặp khách hàng, mã đơn hàng QK42 sau khi nén, hồ sơ dùng cả CRLF và LF, và trường hợp `keep_messages=0`. Tổng cộng đạt **74/74 test** gồm 27 autograder, 27 ca cá nhân và 20 test hạ tầng. Checker xác nhận **39/39 tệp khóa** khớp. [Log autograder](../../lab/results/pytest-core.txt) · [Log test cá nhân](../../lab/results/pytest-student.txt)

Recall có thể đạt 1 ngay cả khi câu trả lời chứa cả nơi ở cũ lẫn mới. Vì vậy test đính chính còn kiểm tra giá trị cũ vắng mặt. Việc giới hạn độ dài ghi chú cũng có thể làm mất một chi tiết ở cuối tin nhắn. Hai bảng chỉ đo mức khớp chuỗi và số token ước lượng trên dữ liệu của lab.

## Bonus và tự đánh giá

| Mục | Phép đối chứng và kết quả | Tự chấm |
|---|---|---:|
| B1 · Ngưỡng tin cậy | Cùng học “Tôi sống ở Huế” rồi nghe “Tôi có thể chuyển đến Lào Cai”. Ngưỡng 0,3 ghi Lào Cai, ngưỡng 0,7 giữ Huế. Ngưỡng cao giảm nguy cơ lưu nhầm dự định nhưng có thể bỏ sót lời xác nhận dè dặt. | 3/3 |
| B2 · Hết hạn sở thích | Tại ngày 8, agent vẫn nhớ trà sen khi tắt hết hạn. Với hạn 7 ngày, agent quên sở thích này, trừ khi người dùng xác nhận lại ở ngày 5. Cả ba lần đều nhớ tên An. Cách này loại được sở thích cũ nhưng có thể xóa sở thích vẫn đúng nếu ít được nhắc. | 3/3 |
| B3 · Model thật | Trong cả chế độ offline và live, Advanced nhớ tên giả Mina sau khi tạo instance mới, Baseline đạt recall 0. Qwen trả lời “My name is Mina.”, khớp tên nhưng dùng sai ngôi. Ở chế độ live, Advanced dùng 110 input token cho hai lượt, Baseline dùng 74. Chạy trên CPU cục bộ có chi phí thời gian và bộ nhớ, phí API bằng 0. | 4/4 |

B1 dùng `PROFILE_CONFIDENCE_THRESHOLD`, B2 dùng `LAB_PREFERENCE_TTL_DAYS` và đồng hồ giả lập để tái hiện ngày xác nhận. Chạy `python lab/tools/test_lab.py lab/tests/student -k bonus -q -s` để xem từng đối chứng. [Log B1 và B2](../../lab/results/bonus-offline.txt)

B3 dùng Qwen2.5-0.5B-Instruct Q4_K_M qua llama.cpp b12774, provider `custom`. Log ghi phản hồi và số token cho cùng câu hỏi ở bốn cấu hình. [Log B3](../../lab/results/bonus-live.txt)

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

**Điểm tự chấm theo rubric**

| Nhóm | Điểm từng tiêu chí | Tổng |
|---|---|---:|
| CP1 | C1 5/5 · C2 10/10 · C3 15/15 | 30/30 |
| CP2 | C4 10/10 | 10/10 |
| CP3 | C5 15/15 · C6 10/10 | 25/25 |
| CP4 | C7 10/10 · C8 10/10 | 20/20 |
| CP5 | C9 5/5 · C10 10/10 | 15/15 |
| **Phần bắt buộc** | **C1–C10** | **100/100** |
| **Bonus** | **B1 3/3 · B2 3/3 · B3 4/4** | **10/10** |

Phần đánh giá live mới có một tình huống nhớ tên. Khả năng xử lý các cách diễn đạt tiếng Việt ngoài các ca đã thử và chất lượng hội thoại dài với model thật vẫn cần thêm dữ liệu để đánh giá.

## AI, tài liệu tham khảo và khó khăn

**Vai trò của AI.** OpenAI Codex đã đọc đề, hướng dẫn triển khai mã, phân tích lỗi và biên soạn báo cáo. Các bước kiểm chứng gồm chạy checker, bộ test, lặp benchmark với trạng thái sạch và đối chiếu bản ghi live. Khó khăn chính là xác định khi nào một địa danh thực sự thay thế nơi ở hiện tại. Quyết định thiết kế là chỉ cập nhật hồ sơ khi nhận diện được lời khẳng định, sau đó kiểm tra bằng cách hỏi lại trong một instance mới.

**Tài liệu tham khảo.** Hợp đồng của lab quy định giao diện và phép đo. Rubric được dùng để đối chiếu từng tiêu chí. Demo live dùng bản model và runtime ghi trong mục bonus. [Hợp đồng](../../docs/contracts.md) · [Hướng dẫn thực hành](../../docs/student_guide.md) · [Rubric](../../docs/RUBRIC.md) · [Model Qwen](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) · [llama.cpp b12774](https://github.com/ggml-org/llama.cpp/releases/tag/b12774)
