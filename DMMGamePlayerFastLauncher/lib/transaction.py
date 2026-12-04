from contextlib import ExitStack
from pathlib import Path
from typing import Callable, Optional


class Transaction(ExitStack):
    """Undo the steps that have completed when a later step fails.

    with Transaction() as tx:
        tx.track(path)                # `path` is restored to what it is now
        path.write_text("...")
        tx.on_rollback(task.delete)   # undo for a step that is not a file
        ...                           # an exception here undoes everything above, newest first
    """

    def __exit__(self, exc_type, exc, traceback) -> Optional[bool]:
        if exc_type is None:
            self.pop_all()
        return super().__exit__(exc_type, exc, traceback)

    def on_rollback(self, undo: Callable[[], object]) -> None:
        self.callback(undo)

    def track(self, *paths: Path) -> None:
        """Restore the files to their current content (or absence) on rollback."""
        for path in paths:
            content = path.read_bytes() if path.exists() else None
            self.callback(self.restore, path, content)

    @staticmethod
    def restore(path: Path, content: Optional[bytes]) -> None:
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(content)
