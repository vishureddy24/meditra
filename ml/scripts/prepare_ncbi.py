"""Convert PubTator NCBI records to JSONL tokens and BIO labels."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ncbi_common import locate_dataset, labels_for_document, parse_file, split_paths, tokenize_words

LABEL_TO_ID = {"O": 0, "B-DISEASE": 1, "I-DISEASE": 2}


def prepare_split(split: str, source: Path, destination: Path, strict: bool) -> tuple[int, int]:
    documents, malformed, _ = parse_file(source)
    rows = []
    for document in documents:
        tokens, _ = tokenize_words(document.text)
        try:
            ner_tags = labels_for_document(document)
        except ValueError as error:
            malformed.append(f"{source.name}: {error}")
            continue
        if len(tokens) != len(ner_tags):
            malformed.append(f"{source.name}:{document.document_id}: token/label count mismatch")
            continue
        rows.append({"document_id": document.document_id, "tokens": tokens, "ner_tags": ner_tags, "ner_tag_ids": [LABEL_TO_ID[tag] for tag in ner_tags]})
    if malformed:
        report = destination.parent / f"{split}_malformed.txt"
        report.write_text("\n".join(malformed) + "\n", encoding="utf-8")
        if strict:
            raise RuntimeError(f"{source.name}: {len(malformed)} malformed records; see {report}")
        print(f"{split}: reported {len(malformed)} source anomalies in {report}")
    with destination.open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=True) + "\n")
    return len(rows), sum(len(row["tokens"]) for row in rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-dir", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("ml/processed_data/ncbi_disease"))
    parser.add_argument("--strict", action="store_true", help="Fail if source anomalies are reported")
    args = parser.parse_args()
    dataset_dir = locate_dataset(args.dataset_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for split, source in split_paths(dataset_dir).items():
        count, token_count = prepare_split(split, source, args.output_dir / f"{split}.jsonl", args.strict)
        summary[split] = {"examples": count, "tokens": token_count}
        print(f"{split}: {count} examples, {token_count} tokens")
    (args.output_dir / "metadata.json").write_text(json.dumps({"labels": LABEL_TO_ID, "source": str(dataset_dir), "splits": summary}, indent=2), encoding="utf-8")
    print(f"processed data: {args.output_dir}")


if __name__ == "__main__":
    main()
