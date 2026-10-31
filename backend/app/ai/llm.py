from langchain_openai import ChatOpenAI
from app.config.settings import settings

def get_llm(temperature=0.3):
    return ChatOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        temperature=temperature,
    )
