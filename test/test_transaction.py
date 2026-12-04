import tempfile
import unittest
from pathlib import Path

from lib.transaction import Transaction


class TestTransaction(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.existing = Path(tmp.name).joinpath("existing.json")
        self.existing.write_text("old")
        self.new = Path(tmp.name).joinpath("new.json")

    def change(self, tx: Transaction):
        tx.track(self.existing, self.new)
        self.existing.unlink()
        self.new.write_text("new")

    def test_commit(self):
        with Transaction() as tx:
            self.change(tx)
        self.assertFalse(self.existing.exists())
        self.assertEqual(self.new.read_text(), "new")

    def test_rollback(self):
        with self.assertRaises(ZeroDivisionError):
            with Transaction() as tx:
                self.change(tx)
                raise ZeroDivisionError
        self.assertEqual(self.existing.read_text(), "old")
        self.assertFalse(self.new.exists())

    def test_rollback_restores_overwritten_file(self):
        with self.assertRaises(ZeroDivisionError):
            with Transaction() as tx:
                tx.track(self.existing)
                self.existing.write_text("new")
                raise ZeroDivisionError
        self.assertEqual(self.existing.read_text(), "old")

    def test_rollback_runs_newest_first(self):
        order = []
        with self.assertRaises(ZeroDivisionError):
            with Transaction() as tx:
                tx.on_rollback(lambda: order.append(1))
                tx.on_rollback(lambda: order.append(2))
                raise ZeroDivisionError
        self.assertEqual(order, [2, 1])

    def test_commit_does_not_undo(self):
        order = []
        with Transaction() as tx:
            tx.on_rollback(lambda: order.append(1))
        self.assertEqual(order, [])


if __name__ == "__main__":
    unittest.main()
