from dotenv import load_dotenv
import os
from langchain_fireworks import ChatFireworks

load_dotenv()

llm = ChatFireworks(
    model="accounts/fireworks/models/glm-5p2",
    api_key=os.getenv("FIREWORKS_API_KEY"),
)

response = llm.invoke("Say hello and introduce yourself in one sentence.")
print(response.content)