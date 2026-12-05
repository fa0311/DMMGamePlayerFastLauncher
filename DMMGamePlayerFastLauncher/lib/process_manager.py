import psutil


class ProcessNotFoundError(LookupError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Process not found: {name}")


class ProcessIdManager:
    process: list[tuple[int, str | None]]

    def __init__(self, _process: list[tuple[int, str | None]] | None = None) -> None:
        if _process is None:
            # Fetch pid + exe in a single process_iter pass. attrs= populates `.info`
            # and yields None for exe when access is denied (same result as the old
            # per-process .exe() try/except), but avoids one syscall per process.
            self.process = [(p.info["pid"], p.info["exe"]) for p in psutil.process_iter(attrs=["pid", "exe"])]
        else:
            self.process = _process

    def __sub__(self, other: "ProcessIdManager") -> "ProcessIdManager":
        process = [x for x in self.process if x not in other.process]
        return ProcessIdManager(process)

    def __add__(self, other: "ProcessIdManager") -> "ProcessIdManager":
        process = list(set(self.process + other.process))
        return ProcessIdManager(process)

    def __repr__(self) -> str:
        return "\n".join([f"{x[0]}: {x[1]}" for x in self.process]) + "\n"

    def new_process(self) -> "ProcessIdManager":
        return ProcessIdManager() - self

    def search(self, name: str) -> int:
        process = [x[0] for x in self.process if x[1] == name]
        if len(process) == 0:
            raise ProcessNotFoundError(name)
        return process[0]

    def search_or_none(self, name: str) -> int | None:
        process = [x[0] for x in self.process if x[1] == name]
        if len(process) != 1:
            return None
        return process[0]
