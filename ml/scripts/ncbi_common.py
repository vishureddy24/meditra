"""Utilities for the official PubTator-style NCBI Disease Corpus."""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable

SPLITS = {
    "train": "NCBItrainset_corpus.txt",
    "development": "NCBIdevelopset_corpus.txt",
    "test": "NCBItestset_corpus.txt",
}
ENTITY_TYPES = {"DiseaseClass", "SpecificDisease", "CompositeMention", "Modifier"}
TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


@dataclass
class Annotation:
    document_id: str
    start: int
    end: int
    text: str
    annotation_type: str
    identifier: str


@dataclass
class Document:
    document_id: str
    title: str
    abstract: str
    annotations: list[Annotation]

    @property
    def text(self) -> str:
        return self.title + " " + self.abstract

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "text": self.text,
            "tokens": tokenize_words(self.text)[0],
            "ner_tags": labels_for_document(self),
        }


def locate_dataset(root: Path | None = None) -> Path:
    """Locate the supplied dataset without assuming a new datasets/ directory."""
    candidates = []
    if root:
        candidates.append(root)
    candidates.extend([Path.cwd() / "dataset", Path.cwd() / "datasets" / "ncbi_disease"])
    for candidate in candidates:
        if all((candidate / filename).is_file() for filename in SPLITS.values()):
            return candidate
    raise FileNotFoundError(
        "Could not find NCBI split files. Expected NCBItrainset_corpus.txt, "
        "NCBIdevelopset_corpus.txt, and NCBItestset_corpus.txt in dataset/."
    )


def parse_file(path: Path) -> tuple[list[Document], list[str], dict[str, int]]:
    documents: list[Document] = []
    malformed: list[str] = []
    field_counts: dict[str, int] = {}
    current_id: str | None = None
    title = ""
    abstract = ""
    annotations: list[Annotation] = []

    def finish() -> None:
        nonlocal current_id, title, abstract, annotations
        if current_id is not None:
            documents.append(Document(current_id, title, abstract, annotations))
        current_id, title, abstract, annotations = None, "", "", []

    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw_line.rstrip("\r")
        if not line:
            finish()
            continue
        parts = line.split("\t")
        if len(parts) == 1 and "|" in line:
            record = line.split("|", 2)
            if len(record) != 3 or record[1] not in {"t", "a"}:
                malformed.append(f"{path.name}:{line_number}: malformed text record")
                continue
            record_id, section, value = record
            if current_id is not None and record_id != current_id:
                finish()
            current_id = record_id
            if section == "t":
                title = value
            else:
                abstract = value
            field_counts[section] = field_counts.get(section, 0) + 1
            continue
        if len(parts) >= 6:
            record_id, start, end, mention, annotation_type = parts[:5]
            identifier = "\t".join(parts[5:])
            try:
                start_number, end_number = int(start), int(end)
            except ValueError:
                malformed.append(f"{path.name}:{line_number}: non-integer span")
                continue
            if current_id != record_id or start_number < 0 or end_number <= start_number:
                malformed.append(f"{path.name}:{line_number}: invalid document or span")
                continue
            annotation = Annotation(record_id, start_number, end_number, mention, annotation_type, identifier)
            actual = (title + " " + abstract)[start_number:end_number]
            if actual != mention:
                malformed.append(f"{path.name}:{line_number}: span text mismatch {mention!r} != {actual!r}")
            annotations.append(annotation)
            field_counts[annotation_type] = field_counts.get(annotation_type, 0) + 1
            continue
        malformed.append(f"{path.name}:{line_number}: unsupported record with {len(parts)} fields")
    finish()
    return documents, malformed, field_counts


def tokenize_words(text: str) -> tuple[list[str], list[tuple[int, int]]]:
    matches = list(TOKEN_PATTERN.finditer(text))
    return [match.group(0) for match in matches], [(match.start(), match.end()) for match in matches]


def labels_for_document(document: Document) -> list[str]:
    tokens, offsets = tokenize_words(document.text)
    labels = ["O"] * len(tokens)
    disease_spans = sorted(
        (annotation.start, annotation.end)
        for annotation in document.annotations
        if annotation.annotation_type in ENTITY_TYPES
    )
    for start, end in disease_spans:
        matching = [index for index, (token_start, token_end) in enumerate(offsets) if token_start >= start and token_end <= end]
        if not matching:
            continue
        for index in matching:
            if labels[index] != "O":
                raise ValueError(f"Overlapping disease annotations in {document.document_id}")
            labels[index] = "B-DISEASE" if index == matching[0] else "I-DISEASE"
    return labels


def split_paths(dataset_dir: Path) -> dict[str, Path]:
    return {split: dataset_dir / filename for split, filename in SPLITS.items()}


def serializable_annotation(annotation: Annotation) -> dict[str, Any]:
    return asdict(annotation)
