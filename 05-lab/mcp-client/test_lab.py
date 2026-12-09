"""Exercise ADK, MCP over HTTP, and weather response formatting without API keys."""

import asyncio
import json
import os
import socket
import sys
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

import uvicorn
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types


class WeatherFixture(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        payload = {"location": {"name": "Hanoi", "region": "Hanoi", "country": "Vietnam"}}
        if query.get("q") != ["Hanoi"] or query.get("key") != ["fixture"]:
            self.send_error(400)
            return
        if url.path == "/current.json":
            payload["current"] = {
                "temp_c": 24, "temp_f": 75.2, "feelslike_c": 24, "feelslike_f": 75.2,
                "condition": {"text": "Sunny"}, "humidity": 65, "wind_kph": 10,
                "wind_mph": 6.2, "wind_dir": "NE", "pressure_mb": 1014, "uv": 4,
                "vis_km": 10, "last_updated": "2026-12-09 10:00",
            }
        elif url.path == "/forecast.json" and query.get("days") == ["3"]:
            day = {
                "maxtemp_c": 26, "maxtemp_f": 78.8, "mintemp_c": 18, "mintemp_f": 64.4,
                "condition": {"text": "Sunny"}, "daily_chance_of_rain": 10,
                "maxwind_kph": 12, "uv": 4,
            }
            payload["forecast"] = {
                "forecastday": [{"date": f"2026-12-{n:02}", "day": day} for n in range(9, 12)]
            }
        else:
            self.send_error(400)
            return
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class ScriptedModel(BaseLlm):
    tool_name: str
    arguments: dict

    async def generate_content_async(self, llm_request, stream=False):
        if llm_request.contents[-1].parts[0].function_response:
            response = llm_request.contents[-1].parts[0].function_response.response
            part = types.Part.from_text(text=json.dumps(response, ensure_ascii=False))
        else:
            names = {
                declaration.name
                for tool in llm_request.config.tools
                for declaration in tool.function_declarations
            }
            assert self.tool_name in names, names
            part = types.Part.from_function_call(name=self.tool_name, args=self.arguments)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


async def run_chat(agent, tool_name, arguments, expected):
    agent.model = ScriptedModel(model="fixture", tool_name=tool_name, arguments=arguments)
    runner = InMemoryRunner(agent=agent)
    try:
        session = await runner.session_service.create_session(app_name=runner.app_name, user_id="lab")
        message = types.Content(role="user", parts=[types.Part.from_text(text=tool_name)])
        replies = [
            event.content.parts[0].text
            async for event in runner.run_async(
                user_id="lab", session_id=session.id, new_message=message,
            )
            if event.is_final_response() and event.content and event.content.parts[0].text
        ]
        assert all(fragment in replies[-1] for fragment in expected), replies
        print(f"PASS Google ADK Runner -> MCP -> {tool_name}({arguments})")
    finally:
        await runner.close()


async def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))
    import weather

    with ThreadingHTTPServer(("127.0.0.1", 0), WeatherFixture) as upstream, closing(socket.socket()) as sock:
        worker = Thread(target=upstream.serve_forever, daemon=True)
        worker.start()
        sock.bind(("127.0.0.1", 0))
        os.environ["MCP_SERVER_URL"] = f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
        weather.WEATHERAPI_BASE = f"http://127.0.0.1:{upstream.server_port}"
        weather.API_KEY = "fixture"
        from weather_agent import root_agent

        server = uvicorn.Server(uvicorn.Config(weather.mcp.streamable_http_app(), log_level="warning"))
        serving = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    await asyncio.sleep(0.05)
            await run_chat(root_agent, "health_check", {}, ["Weather MCP Server is running"])
            await run_chat(root_agent, "get_current_weather", {"city": "Hanoi"}, ["Hanoi", "24°C"])
            await run_chat(root_agent, "get_forecast", {"city": "Hanoi", "days": 3},
                           ["2026-12-09", "2026-12-10", "2026-12-11"])
            await run_chat(root_agent, "get_forecast", {"city": "Hanoi", "days": 0}, ["at least one day"])
        finally:
            server.should_exit = True
            await serving
            upstream.shutdown()
            worker.join()


if __name__ == "__main__":
    asyncio.run(main())
