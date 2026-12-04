class Dump:
    @classmethod
    def dump(cls) -> dict:
        """The constants of the class, for the debug log."""
        return {k: v for k, v in vars(cls).items() if not k.startswith("__")}
