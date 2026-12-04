"""Inspect the supplied NCBI Disease Corpus before preprocessing."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ncbi_common import locate_dataset, parse_file, split_paths, tokenize_words, labels_for_document


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-dir", type=Path)
    args = parser.parse_args()
    dataset_dir = locate_dataset(args.dataset_dir)
    print(f"dataset_dir: {dataset_dir}")
    for split, path in split_paths(dataset_dir).items():
        documents, malformed, frequencies = parse_file(path)
        label_counts = Counter()
        token_sample = []
        for document in documents:
            try:
                label_counts.update(labels_for_document(document))
            except ValueError as error:
                malformed.append(str(error))
            if not token_sample:
                token_sample = tokenize_words(document.text)[0][:30]
        print(f"\n[{split}] {path.name}")
        print(f"examples: {len(documents)}")
        print(f"fields/annotation types: {frequencies}")
        print(f"sample record: {documents[0].to_dict() if documents else None}")
        print(f"token sample: {token_sample}")
        print(f"BIO label frequencies: {dict(label_counts)}")
        print(f"malformed records: {len(malformed)}")
        for issue in malformed[:5]:
            print(f"  - {issue}")
        if not documents or not any(document.annotations for document in documents):
            raise RuntimeError(f"{path} does not contain expected disease annotations")
        if malformed:
            print("WARNING: malformed records were reported; preprocessing will fail unless explicitly allowed.")


if __name__ == "__main__":
    main()
