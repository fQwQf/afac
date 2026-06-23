from pathlib import Path


class Cache:
    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir

    def get(self, key: str) -> object | None:
        raise NotImplementedError

    def set(self, key: str, value: object) -> None:
        raise NotImplementedError
