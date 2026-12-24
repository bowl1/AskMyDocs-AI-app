import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_deepseek import ChatDeepSeek
from . import prompts

load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")


# 按链名称缓存客户端：首次调用才初始化，导入模块和运行隔离测试时不需要密钥。
@lru_cache(maxsize=5)
def get_chain(name):
    key = os.getenv("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY not configured")
    # 限制每次模型调用的等待、重试和输出规模；不代表整个摘要请求的总耗时上限。
    llm = ChatDeepSeek(model="deepseek-chat", temperature=0, api_key=key,
                      timeout=60, max_retries=1, max_tokens=1500)
    # 链名称对应 prompts 中的模板；统一将模型消息解析为字符串。
    return getattr(prompts, name + "_prompt") | llm | StrOutputParser()
