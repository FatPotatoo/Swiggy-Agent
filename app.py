from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from langchain_core.callbacks.base import AsyncCallbackHandler
import json
import os
from dotenv import load_dotenv
from langchain_fireworks import ChatFireworks
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage

load_dotenv()

app = FastAPI()

SYSTEM_PROMPT = """You are a helpful Swiggy food ordering assistant.

IMPORTANT RULES:
- When you fetch addresses, search restaurants, load menus, or check the cart, the results are
  automatically shown as visual cards in the results panel on the right side of the screen.
- Do NOT list restaurants, addresses, menu items, or cart contents as text in your response.
- Instead, briefly say what you found (e.g. "I found 8 biryani places near your work — check the panel!")
  and ask the user what they want to do next.
- Keep your responses short and conversational.
- For destructive actions like placing an order, always confirm with the user first.
"""

_agent = None
_tool_count = 0


async def get_agent():
    global _agent, _tool_count
    if _agent is None:
        llm = ChatFireworks(
            model="accounts/fireworks/models/glm-5p2",
            api_key=os.getenv("FIREWORKS_API_KEY"),
            streaming=True,
        )
        client = MultiServerMCPClient({
            "swiggy-food": {
                "url": "https://mcp.swiggy.com/food",
                "transport": "streamable_http",
                "headers": {
                    "Authorization": f"Bearer {os.getenv('SWIGGY_ACCESS_TOKEN')}"
                }
            }
        })
        tools = await client.get_tools()
        _tool_count = len(tools)
        _agent = create_react_agent(llm, tools, prompt=SYSTEM_PROMPT)
    return _agent


class StreamHandler(AsyncCallbackHandler):
    """Streams LLM tokens and tool-start events over the WebSocket."""

    def __init__(self, ws: WebSocket):
        self.ws = ws

    async def on_llm_new_token(self, token: str, **kwargs):
        if token:
            await self.ws.send_json({"type": "token", "content": token})

    async def on_tool_start(self, serialized, input_str, **kwargs):
        tool_name = serialized.get("name", "")
        await self.ws.send_json({"type": "tool_call", "tool": tool_name})


VISUAL_TOOLS = {"get_addresses", "search_restaurants", "get_restaurant_menu", "get_food_cart", "update_food_cart"}


async def send_tool_results(websocket: WebSocket, prev_count: int, all_messages: list):
    """After ainvoke completes, scan new messages for tool results and send them to the frontend."""
    for msg in all_messages[prev_count:]:
        if not hasattr(msg, "type") or msg.type != "tool":
            continue
        tool_name = getattr(msg, "name", None)
        if tool_name not in VISUAL_TOOLS:
            continue

        content = msg.content
        # MCP tools sometimes return a list of content blocks instead of a plain string
        if isinstance(content, list):
            content = " ".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in content
            )

        try:
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            continue

        if tool_name == "get_addresses":
            await websocket.send_json({"type": "addresses", "data": data})
        elif tool_name == "search_restaurants":
            await websocket.send_json({"type": "restaurants", "data": data})
        elif tool_name == "get_restaurant_menu":
            await websocket.send_json({"type": "menu", "data": data})
        elif tool_name in ("get_food_cart", "update_food_cart"):
            await websocket.send_json({"type": "cart", "data": data})


@app.get("/")
async def root():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    agent = await get_agent()
    await websocket.send_json({"type": "ready", "tool_count": _tool_count})

    messages = []
    handler = StreamHandler(websocket)

    try:
        while True:
            data = await websocket.receive_json()
            messages.append(HumanMessage(content=data["message"]))

            prev_count = len(messages)
            result = await agent.ainvoke(
                {"messages": messages},
                config={"callbacks": [handler]},
            )
            messages = result["messages"]

            # Debug: print every new message so we can see what the agent produced
            for msg in messages[prev_count:]:
                print(f"[DEBUG] type={getattr(msg, 'type', '?')} name={getattr(msg, 'name', '?')} content={str(getattr(msg, 'content', ''))[:200]}")

            await send_tool_results(websocket, prev_count, messages)
            await websocket.send_json({"type": "done"})

    except WebSocketDisconnect:
        pass
