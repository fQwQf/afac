import json
from pathlib import Path

from afac.models import Question


def load_questions(path: Path) -> list[Question]:
    raise NotImplementedError


def load_all_questions(data_dir: Path, split: str) -> list[Question]:
    raise NotImplementedError


def save_json(obj: object, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def load_json(path: Path) -> object:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
