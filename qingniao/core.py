"""青鸟 —— 邮箱通道算子 v1

道统出处：李商隐《无题》：「蓬山此去无多路，青鸟殷勤
为探看。」青鸟传信，虽远必达。

工程映射：体系邮箱通道层。信封队列、投递通道注入
（transport 可替换，测试不真发信）、失败重试、回执留痕。

铭文：青鸟殷勤，虽远必达。
"""

from __future__ import annotations

import copy
from typing import Any, Callable, Dict, List, Optional

Transport = Callable[[Dict[str, str]], None]
"""投递通道：收到信封（收件人、主题、正文）即投递，失败则抛错。"""


class QingniaoError(Exception):
    """青鸟算子业务异常。"""


class QingniaoPost:
    """青鸟驿：信封队列与重试投递。

    - enqueue：入队一封（收件人、主题、正文不可空）。
    - deliver_all：逐封投递；失败按重试上限再试，
      仍败则记 failed，不阻塞后续信封。
    - status：查某封投递状态（pending/sent/failed）。
    """

    def __init__(self, transport: Transport, max_retries: int = 2) -> None:
        if not callable(transport):
            raise QingniaoError("投递通道须可调用")
        if max_retries < 0:
            raise QingniaoError("重试上限不得为负")
        self.transport = transport
        self.max_retries = max_retries
        self.queue: List[Dict[str, Any]] = []
        self.events: List[Dict[str, Any]] = []

    def _log(self, kind: str, detail: Dict[str, Any]) -> None:
        self.events.append({"kind": kind, "detail": detail})

    def enqueue(self, to: str, subject: str, body: str) -> int:
        """信封入队，返回队列序号。"""
        if not to.strip() or not subject.strip() or not body.strip():
            raise QingniaoError("收件人、主题与正文不可为空")
        envelope = {"to": to.strip(), "subject": subject.strip(),
                    "body": body.strip()}
        self.queue.append({"envelope": envelope, "status": "pending",
                           "attempts": 0, "error": None})
        self._log("enqueued", {"to": envelope["to"]})
        return len(self.queue) - 1

    def deliver_all(self) -> List[Dict[str, Any]]:
        """逐封投递，失败重试至上限。"""
        for item in self.queue:
            if item["status"] == "sent":
                continue
            last_error: Optional[str] = None
            for attempt in range(self.max_retries + 1):
                item["attempts"] = attempt + 1
                try:
                    self.transport(item["envelope"])
                    item["status"] = "sent"
                    item["error"] = None
                    last_error = None
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = str(exc)
                    self._log("retry", {"to": item["envelope"]["to"],
                                        "attempt": attempt + 1})
            if last_error is not None:
                item["status"] = "failed"
                item["error"] = last_error
            self._log("delivered" if item["status"] == "sent" else "failed",
                      {"to": item["envelope"]["to"],
                       "attempts": item["attempts"]})
        return copy.deepcopy(self.queue)

    def status(self, seq: int) -> str:
        """查某封状态。越界即拒。"""
        if not 0 <= seq < len(self.queue):
            raise QingniaoError(f"序号 {seq} 不在队列之内")
        return self.queue[seq]["status"]

    def ledger(self) -> List[Dict[str, Any]]:
        """导出事件留痕（只读深拷贝）。"""
        return copy.deepcopy(self.events)
