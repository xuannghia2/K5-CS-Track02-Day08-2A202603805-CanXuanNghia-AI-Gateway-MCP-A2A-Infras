"""Google ADK agent for the weather MCP server."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk import Agent
from google.adk.tools.mcp_tool.mcp_toolset import (
    McpToolset,
    StreamableHTTPConnectionParams,
)

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8085/mcp")

root_agent = Agent(
    name="weather_agent",
    model="gemini-2.5-flash",
    description="Answers questions about current weather and short-term forecasts.",
    instruction=(
        "Reply in the user's language. Ask for the city if it is missing. "
        "Use get_current_weather for current conditions and get_forecast for "
        "forecasts. Forecasts cover up to three days. Use health_check for "
        "requests about the server's status. Base weather answers on the tool "
        "response and explain any error or unavailable data to the user."
    ),
    tools=[
        McpToolset(
            connection_params=StreamableHTTPConnectionParams(url=MCP_SERVER_URL, timeout=30.0),
        )
    ],
)
