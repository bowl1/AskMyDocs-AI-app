import pytest
from langchain_runner import qa


@pytest.fixture(autouse=True)
def allow_questions(monkeypatch, request):
    # 审核是独立的模型调用；与它无关的测试默认放行，test_safety.py 单独验证。
    if request.node.path.name != "test_safety.py":
        monkeypatch.setattr(qa, "screen_question", lambda *args: False)
