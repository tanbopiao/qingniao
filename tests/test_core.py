"""青鸟算子行为测试。"""

import unittest
from qingniao.core import QingniaoPost, QingniaoError


class TestQingniao(unittest.TestCase):
    def test_deliver_success(self):
        sent = []
        post = QingniaoPost(sent.append)
        post.enqueue("a@b.com", "问候", "见字如面")
        post.deliver_all()
        self.assertEqual(post.status(0), "sent")
        self.assertEqual(sent[0]["to"], "a@b.com")

    def test_retry_then_success(self):
        calls = []

        def flaky(envelope):
            calls.append(envelope["to"])
            if len(calls) < 2:
                raise RuntimeError("驿路阻")
        post = QingniaoPost(flaky, max_retries=2)
        post.enqueue("a@b.com", "问", "安")
        post.deliver_all()
        self.assertEqual(post.status(0), "sent")
        self.assertEqual(post.queue[0]["attempts"], 2)

    def test_exhausted_retries_fails(self):
        def dead(envelope):
            raise RuntimeError("断驿")
        post = QingniaoPost(dead, max_retries=1)
        post.enqueue("a@b.com", "问", "安")
        post.enqueue("c@d.com", "再问", "再安")
        post.deliver_all()
        self.assertEqual(post.status(0), "failed")
        self.assertIn("断驿", post.queue[0]["error"])
        self.assertEqual(post.status(1), "failed")
        self.assertEqual(post.queue[1]["status"], "failed")

    def test_empty_fields_rejected(self):
        post = QingniaoPost(lambda e: None)
        with self.assertRaises(QingniaoError):
            post.enqueue(" ", "主题", "正文")

    def test_status_out_of_range(self):
        post = QingniaoPost(lambda e: None)
        with self.assertRaises(QingniaoError):
            post.status(0)


if __name__ == "__main__":
    unittest.main()
