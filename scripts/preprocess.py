from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from loguru import logger

from afac.config import settings
from afac.models import Document
from afac.preprocessing.entity import EntityExtractor
from afac.preprocessing.indexer import IndexBuilder
from afac.preprocessing.parser import CompositeParser
from afac.preprocessing.structure import StructureExtractor
from afac.utils.io import save_json


async def preprocess_domain(
    raw_dir: Path,
    output_dir: Path,
    domain: str,
    doc_id_map: dict[str, str],
) -> list[Document]:
    parser = CompositeParser()
    structure_extractor = StructureExtractor()
    entity_extractor = EntityExtractor()
    documents: list[Document] = []

    files = sorted(raw_dir.rglob("*"))
    for file_path in files:
        if not parser.supports(file_path):
            continue

        doc_id = doc_id_map.get(file_path.stem, file_path.stem)
        try:
            doc = await parser.parse(file_path, doc_id, domain)
            doc = structure_extractor.extract(doc)
            doc = entity_extractor.extract(doc)
            documents.append(doc)
            logger.info(f"Parsed {domain}/{doc_id}: {len(doc.paragraphs)} paragraphs")
        except Exception as e:
            logger.error(f"Failed to parse {file_path}: {e}")

    domain_output = output_dir / domain
    domain_output.mkdir(parents=True, exist_ok=True)

    for doc in documents:
        save_json(doc.model_dump(mode="json"), domain_output / f"{doc.doc_id}.json")

    builder = IndexBuilder()
    builder.build_all(documents, output_dir / "index")
    logger.info(f"Domain {domain} done: {len(documents)} documents")
    return documents


def save_all_doc_meta(documents: list[Document], output_dir: Path) -> None:
    meta = {
        doc.doc_id: {
            "domain": doc.domain,
            "title": doc.title,
            "paragraph_count": len(doc.paragraphs),
            "table_count": len(doc.tables),
        }
        for doc in documents
    }
    save_json(meta, output_dir / "index" / "doc_meta.json")


def load_doc_id_map(raw_dir: Path) -> dict[str, str]:
    map_path = raw_dir.parent / "doc_id_map.json"
    if map_path.exists():
        with open(map_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", type=str, default="all", help="Domain to preprocess")
    args = parser.parse_args()

    raw_root = settings.DATA_DIR / "raw"
    output_root = settings.PROCESSED_DIR
    output_root.mkdir(parents=True, exist_ok=True)

    doc_id_map = load_doc_id_map(raw_root)

    domains = [d.name for d in raw_root.iterdir() if d.is_dir()]
    if args.domain != "all":
        domains = [args.domain] if args.domain in domains else []

    all_documents: list[Document] = []
    for domain in domains:
        docs = await preprocess_domain(raw_root / domain, output_root, domain, doc_id_map)
        all_documents.extend(docs)

    save_all_doc_meta(all_documents, output_root)
    logger.info(f"Preprocessing completed: {len(all_documents)} documents in total")


if __name__ == "__main__":
    asyncio.run(main())
