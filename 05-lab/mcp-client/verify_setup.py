"""Verify MCP discovery and tool execution without invoking Gemini."""

import argparse
import asyncio
import os
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from weather_agent.agent import MCP_SERVER_URL, root_agent

EXPECTED_TOOLS = {"get_current_weather", "get_forecast", "health_check"}


async def call_text(session: ClientSession, name: str, arguments: dict) -> str:
    result = await session.call_tool(name, arguments)
    if result.isError:
        raise RuntimeError(f"The server reported a tool error for {name}.")
    return "\n".join(part.text for part in result.content if part.type == "text")


async def verify(city: str | None) -> None:
    toolset = root_agent.tools[0]
    try:
        tools = {tool.name for tool in await toolset.get_tools()}
        missing = EXPECTED_TOOLS - tools
        if missing:
            raise RuntimeError(f"ADK could not discover: {', '.join(sorted(missing))}")
        print("ADK discovered:", ", ".join(sorted(tools)))
    finally:
        await toolset.close()

    async with streamable_http_client(MCP_SERVER_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            health = await call_text(session, "health_check", {})
            if "Weather MCP Server is running" not in health:
                raise RuntimeError("Unexpected health_check response.")
            print(health)
            if city:
                for name, args, prefix in (
                    ("get_current_weather", {"city": city}, "Current Weather for "),
                    ("get_forecast", {"city": city, "days": 3}, "Weather Forecast for "),
                ):
                    response = await call_text(session, name, args)
                    if not response.strip().startswith(prefix):
                        raise RuntimeError(f"{name}: {response}")
                    print(response.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city", help="Also verify both weather tools for this city.")
    args = parser.parse_args()
    try:
        asyncio.run(verify(args.city))
    except Exception as exc:
        print(f"MCP verification failed: {exc}", file=sys.stderr)
        return 1

    key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not key or key == "your_gemini_api_key":
        print("Set GOOGLE_API_KEY in mcp-client/.env to chat with Gemini.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
