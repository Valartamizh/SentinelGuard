import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.storage.event_queue import EventQueue
from src.transport.event_sender import EventSender


class DeliveryRecoveryTests(unittest.TestCase):
    def test_timeout_and_incomplete_receipt_retry_same_durable_event(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.db"
            EventQueue(path).enqueue({"eventId": "fixture-1"})
            queue = EventQueue(path)
            client = Mock()
            attempts = []
            done = threading.Event()
            def submit(credential, payload):
                attempts.append(payload["events"][0]["eventId"])
                self.assertEqual(queue.get_pending_count(), 1)
                if len(attempts) == 1:
                    raise TimeoutError("test interruption")
                if len(attempts) == 2:
                    return {"status": "ACCEPTED", "processedCount": 0, "duplicateCount": 0}
                done.set()
                return {"status": "ACCEPTED", "processedCount": 0, "duplicateCount": 1}
            client.send_event_batch.side_effect = submit
            sender = EventSender(client, lambda: "test", queue, send_interval=0.01)
            sender._current_backoff = 0.01
            sender.start()
            try:
                self.assertTrue(done.wait(4))
            finally:
                sender.stop()
            self.assertEqual(attempts, ["fixture-1"] * 3)
            self.assertEqual(EventQueue(path).get_pending_count(), 0)
