"""评测使用的模型计数器；只读取提供商返回的实际 usage，不用字符数冒充 token。"""
from langchain_core.callbacks import BaseCallbackHandler


class UsageCounter(BaseCallbackHandler):
    def __init__(self):
        self.calls = 0
        self.reported_calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def on_llm_end(self, response, **kwargs):
        self.calls += 1
        usage = (response.llm_output or {}).get("token_usage") or {}
        input_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if input_tokens is None or output_tokens is None:
            generation = response.generations[0][0] if response.generations and response.generations[0] else None
            metadata = getattr(getattr(generation, "message", None), "usage_metadata", None) or {}
            input_tokens, output_tokens = metadata.get("input_tokens"), metadata.get("output_tokens")
        if input_tokens is not None and output_tokens is not None:
            self.reported_calls += 1
            self.input_tokens += input_tokens
            self.output_tokens += output_tokens

    def snapshot(self):
        return {"completed_model_calls": self.calls, "calls_with_usage": self.reported_calls,
                "input_tokens": self.input_tokens if self.reported_calls else None,
                "output_tokens": self.output_tokens if self.reported_calls else None,
                "usage_complete": self.calls == self.reported_calls}
