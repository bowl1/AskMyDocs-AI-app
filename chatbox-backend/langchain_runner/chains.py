import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_deepseek import ChatDeepSeek
from . import prompts

load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")


@lru_cache(maxsize=4)
def get_chain(name):
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY not configured")
    llm = ChatDeepSeek(model="deepseek-chat", temperature=0, api_key=key,
                      timeout=60, max_retries=1, max_tokens=1500)
    return getattr(prompts, name + "_prompt") | llm | StrOutputParser()
