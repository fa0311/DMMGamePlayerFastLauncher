def dump(namespace: type) -> dict:
    """The constants of a class that is used as a namespace."""
    return {k: v for k, v in vars(namespace).items() if not k.startswith("__")}
