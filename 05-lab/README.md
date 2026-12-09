# Lab 05 — Weather Agent qua MCP

```text
ADK Web → weather_agent (Gemini) → FastMCP (/mcp) → WeatherAPI.com
                                  Streamable HTTP
```

Google ADK khám phá ba công cụ của server qua MCP. Gemini chọn công cụ và tham số. ADK thực thi lời gọi rồi chuyển kết quả về Gemini để trả lời.

| Công cụ | Kết quả |
| --- | --- |
| `get_current_weather(city)` | Nhiệt độ, độ ẩm, gió và điều kiện thời tiết hiện tại |
| `get_forecast(city, days)` | Dự báo từ 1 đến 3 ngày, mặc định 3 ngày |
| `health_check()` | Trạng thái của MCP server |

## Chạy trên Windows

Cần Python 3.12 và [uv](https://docs.astral.sh/uv/getting-started/installation/). Chạy mỗi khối trong một cửa sổ PowerShell riêng, bắt đầu từ thư mục `05-lab`.

**Cửa sổ 1 — MCP server**

```powershell
cd mcp-server
uv sync --locked --python 3.12
$env:WEATHERAPI_KEY = Read-Host "WeatherAPI key" -MaskInput
uv run --locked python weather.py
```

Lấy khóa ở [WeatherAPI](https://www.weatherapi.com/). Có thể bỏ dòng nhập khóa nếu chỉ chạy kiểm tra kết nối và `health_check`. Server mặc định nghe tại `http://127.0.0.1:8085/mcp`.

**Cửa sổ 2 — ADK Web**

```powershell
cd mcp-client
uv sync --locked --python 3.12
Copy-Item .env.example .env
notepad .env
uv run --locked python verify_setup.py
uv run --locked adk web
```

Chỉ chạy `Copy-Item` khi tạo `.env` lần đầu. Điền khóa từ [Google AI Studio](https://aistudio.google.com/apikey) vào `GOOGLE_API_KEY`. Mở [ADK Web](http://127.0.0.1:8000/), chọn `weather_agent`, rồi hỏi “Thời tiết Hà Nội hiện tại thế nào?” hoặc “Dự báo thời tiết Đà Nẵng trong 3 ngày”.

Sau khi chạy `uv sync`, có thể gọi trực tiếp `& .\.venv\Scripts\python.exe weather.py`, `& .\.venv\Scripts\python.exe verify_setup.py` và `& .\.venv\Scripts\adk.exe web` tại thư mục tương ứng.

## Kiểm tra

Từ `mcp-client`:

```powershell
uv run --locked python test_lab.py
uv run --locked python verify_setup.py
uv run --locked python verify_setup.py --city Hanoi
```

- `test_lab.py` tự chạy hai server HTTP nội bộ. ADK Runner thực thi lời gọi MCP và nhận kết quả thời tiết. Bài kiểm tra dùng mô hình theo kịch bản và dữ liệu thời tiết cố định, gồm trạng thái server, thời tiết hiện tại, dự báo 3 ngày và số ngày không hợp lệ.
- `verify_setup.py` kiểm tra ADK khám phá đủ công cụ và gọi `health_check` trên server đang chạy. Thêm `--city Hanoi` để kiểm tra hai công cụ bằng WeatherAPI thật khi server có khóa.
- Để kiểm tra toàn bộ luồng với Gemini và WeatherAPI thật, nhập cả hai khóa rồi gửi câu hỏi qua ADK Web.

## Cấu hình

| Biến | Nơi đặt | Mặc định |
| --- | --- | --- |
| `WEATHERAPI_KEY` | Môi trường server | Cần cho dữ liệu thời tiết thật |
| `GOOGLE_API_KEY` | `mcp-client/.env` | Cần cho Gemini |
| `MCP_SERVER_URL` | `mcp-client/.env` | `http://127.0.0.1:8085/mcp` |
| `PORT` | Môi trường server | `8085` khi chạy Python trực tiếp, `8080` trong Docker |
| `MCP_HOST` | Môi trường server | `127.0.0.1` khi chạy local, `0.0.0.0` trong Docker và Cloud Run |

Trên Cloud Run, đặt `MCP_SERVER_URL` thành URL của dịch vụ kèm đường dẫn `/mcp`.
