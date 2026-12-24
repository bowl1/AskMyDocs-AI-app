"""HTTP 断开后停止后续步骤；不能撤销提供商已经收到的同步模型请求。"""


class OperationCancelled(Exception):
    pass


def check_cancelled(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise OperationCancelled()


class OperationRejected(ValueError):
    """A deliberate input-limit rejection with a safe message for the user."""
