import asyncio
import os
from dotenv import load_dotenv
from langchain_fireworks import ChatFireworks
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage

load_dotenv()

llm = ChatFireworks(
    model="accounts/fireworks/models/glm-5p2",
    api_key=os.getenv("FIREWORKS_API_KEY"),
)

async def main():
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
    print(f"Loaded {len(tools)} Swiggy tools: {[t.name for t in tools]}\n")

    agent = create_react_agent(llm, tools)
    messages = []

    print("Swiggy Agent ready! Type 'quit' to exit.\n")

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("quit", "exit", "q"):
            break
        if not user_input:
            continue

        messages.append(HumanMessage(content=user_input))
        response = await agent.ainvoke({"messages": messages})
        messages = response["messages"]

        print(f"\nAgent: {messages[-1].content}\n")

if __name__ == "__main__":
    asyncio.run(main())
