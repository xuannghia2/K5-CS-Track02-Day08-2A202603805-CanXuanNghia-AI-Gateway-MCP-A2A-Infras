# Bài làm Day 08 — AI Gateway, MCP và A2A

## Kết quả tự chấm

| Bài | Test đạt | Điểm |
| --- | ---: | ---: |
| A1 — Agent Card và tra cứu vận đơn | 8/8 | 15/15 |
| A2 — Task đổi lịch nhiều lượt và huỷ task | 7/7 | 20/20 |
| A3 — Router khám phá và giao việc | 9/9 | 15/15 |
| R1 — Durable journal | 8/8 | 15/15 |
| R2 — Idempotency ledger và đối soát | 8/8 | 15/15 |
| R3 — LangGraph chờ duyệt qua restart | 8/8 | 20/20 |
| Capstone — Agent A2A sống qua restart | 6/6 | +20/20 |

**Tổng cộng 54/54 test đạt. Điểm chính 100/100 và điểm cộng 20/20.**

Chạy lại trên PowerShell từ thư mục gốc repo. Lần chấm trên Windows dùng Python 3.12.

```powershell
uv venv --python 3.12
uv pip install -r assignments/requirements.txt
Set-Location assignments
& ..\.venv\Scripts\python.exe grade.py
```

Bài Weather Agent dùng môi trường riêng cho MCP server và ADK client. Xem [hướng dẫn chạy và kiểm tra Lab 05](05-lab/README.md).

## Kết quả demo

- **01–03:** Luồng gửi kết quả function calling về mô hình chạy với phản hồi Gemini theo kịch bản. MCP qua stdio, MCP qua HTTP có xác thực, tool registry và versioning đều chạy thành công.
- **04:** Kiểm tra AI Gateway, MCP Gateway, admission gate, OAuth audience, A2A, durable execution, LangGraph và cô lập tenant đều đạt. Trong demo giới hạn đồng thời, p95 của tenant A là 65 ms khi chạy riêng, 967 ms khi dùng chung backend và 65 ms sau khi áp giới hạn đồng thời cho tenant B.
- **05:** ADK Web hiển thị `weather_agent`. ADK kết nối MCP qua HTTP và khám phá đủ ba tool. Bốn ca tích hợp với dữ liệu mẫu đều đạt. Phiên chat dùng Gemini và WeatherAPI thật cần khóa của hai dịch vụ. Docker engine cục bộ chưa chạy ở lần kiểm tra này.

## Câu hỏi thảo luận

### A1 — Agent Card và task một lượt

1. Vận đơn không tồn tại là `FAILED` vì agent nhận đúng loại yêu cầu nhưng không có bản ghi. Yêu cầu hoàn tiền gửi nhầm là `REJECTED` vì nó nằm ngoài skill. Client có thể kiểm tra lại mã vận đơn ở trường hợp đầu và định tuyến sang agent hoàn tiền ở trường hợp sau.
2. JSON artifact cung cấp các trường ổn định để client kiểm tra schema, lưu dữ liệu và dùng tiếp trong workflow. Text part giúp người dùng đọc tóm tắt.

### A2 — Task nhiều lượt

1. Session trong RAM mất khi tiến trình restart và chỉ có ở replica đã nhận lượt đầu. Với nhiều replica, cần lưu cả task và dữ liệu hội thoại trong kho chung, hoặc giữ task trên cùng replica khi nó còn hoạt động.
2. `INPUT_REQUIRED` giữ cuộc hội thoại mở để người dùng sửa ngày trên cùng task. `FAILED` kết thúc task sau khi hết số lần thử.

### A3 — Định tuyến agent

1. Registry có thể nằm trong control plane hoặc một kho cấu hình tập trung. Nhóm vận hành chịu trách nhiệm duyệt chủ sở hữu, endpoint và Agent Card. Có thể lưu phiên bản đã duyệt để phát hiện thay đổi, tương tự admission gate của MCP.
2. Có thể áp dụng quy tắc định tuyến theo phiên bản tương thích, ưu tiên ổn định hoặc tỉ lệ chuyển tiếp khi rollout. Cần quy định rõ lựa chọn mặc định và giữ agent cũ cho task đang chạy.
3. Agent đã nhận task mới có trạng thái hội thoại và `context_id` tương ứng. Registry có thể đổi từ lúc giao việc đến lúc trả lời nên router dùng `task_owner`.

### R1 — Durable journal

1. Thời gian, số ngẫu nhiên và dữ liệu đọc từ DB có thể đổi khi chạy lại. Ghi kết quả qua `step` giúp lần replay dùng cùng giá trị và đi qua cùng các nhánh.
2. Đổi thứ tự có thể khiến tên bước mới không khớp với journal tại cùng vị trí. Workflow versioning duy trì hành vi cũ cho run đang chạy và cho run mới dùng logic mới.
3. Nếu API đã trừ tiền rồi worker chết trước khi SQLite commit kết quả của `charge_card`, journal chưa có bước đó. Replay sẽ gọi API thêm lần nữa. Bước này cần khóa idempotency hoặc đối soát với API.

### R2 — Idempotency ledger

1. Ghi `pending` trước để retry biết đã có ý định hoàn tiền và cần đối soát. Nếu ghi sau, crash ngay sau khi API hoàn tiền sẽ khiến worker mới thiếu thông tin về lần gọi trước.
2. Có thể tra theo mã giao dịch nghiệp vụ từ webhook, báo cáo đối soát hoặc sổ giao dịch của nhà cung cấp. Khi thiếu nguồn xác nhận đáng tin cậy và khóa đã hết hiệu lực, chuyển ca sang đối soát thủ công trước khi retry.
3. Một key đại diện cho một ý định cụ thể. Nếu số tiền đổi, kết quả cũ sẽ mô tả một giao dịch khác với yêu cầu hiện tại, nên ledger trả `IdempotencyConflict`.

### R3 — LangGraph

1. Kiểm tra số lần thông báo sau resume sẽ hỏng vì LangGraph chạy lại node chứa `interrupt()` từ đầu. Tách thông báo thành node trước bước chờ duyệt giúp checkpoint lưu phần đã hoàn thành.
2. Khóa `<thread_id>:refund` được dùng lại khi worker chết sau khi API xử lý nhưng trước khi checkpoint. API thanh toán nhận diện lần gọi lặp và trả kết quả cũ.
3. R1 ghi kết quả ở từng lời gọi `step`. LangGraph lưu trạng thái và vị trí tiếp tục theo các node. Side effect trong một node vẫn cần cơ chế idempotency riêng khi node có thể chạy lại.

### Capstone — Task A2A sống qua restart

1. SQLite cục bộ giúp một tiến trình khôi phục task sau restart. Với hai replica tiêu chuẩn, cần kho trạng thái chung, quyền sở hữu lượt xử lý theo task và cơ chế idempotency nhất quán ở API thanh toán.
2. Có thể lưu yêu cầu chờ duyệt trong metadata của task hoặc dùng một bản ghi chung và cập nhật bằng một transaction. Cách này giảm lỗi đồng bộ, đổi lại schema và truy vấn nghiệp vụ phụ thuộc nhiều hơn vào cách lưu task.
3. Có thể ánh xạ task A2A sang một LangGraph `thread_id` tất định có namespace theo tenant. Khi nhận phản hồi hợp lệ vào task, tải checkpoint tương ứng và gọi `Command(resume=...)`. Sau đó cập nhật trạng thái và artifact của task A2A.

## Nộp bài

Đề yêu cầu link repo GitHub của người học kèm kết quả `python grade.py`. Có thể dùng fork của repo khóa học hoặc một repo khác thuộc tài khoản của bạn nếu nơi nộp bài chấp nhận. Chỉ đưa source và kết quả chấm lên GitHub. Giữ các khóa API trong biến môi trường hoặc `.env` cục bộ.
