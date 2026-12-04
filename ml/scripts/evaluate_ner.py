"""Evaluate the saved disease NER model on the official NCBI test split only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from datasets import load_dataset
from sklearn.metrics import classification_report, confusion_matrix
from transformers import AutoModelForTokenClassification, AutoTokenizer, Trainer, TrainingArguments

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_ner import LABELS, compute_metrics, make_tokenized


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("ml/processed_data/ncbi_disease"))
    parser.add_argument("--model-dir", type=Path, default=Path("ml/models/medical_ner"))
    args = parser.parse_args()
    test = load_dataset("json", data_files={"test": str(args.data_dir / "test.jsonl")})["test"]
    tokenizer = AutoTokenizer.from_pretrained(str(args.model_dir), use_fast=True)
    tokenized = make_tokenized(test, tokenizer, tokenizer.model_max_length if tokenizer.model_max_length < 10000 else 512)
    model = AutoModelForTokenClassification.from_pretrained(str(args.model_dir))
    trainer = Trainer(model=model, args=TrainingArguments(output_dir=str(args.model_dir / "evaluation"), report_to=[]), tokenizer=tokenizer)
    prediction = trainer.predict(tokenized)
    metrics = compute_metrics((prediction.predictions, prediction.label_ids))
    expected, predicted = [], []
    for logits, labels in zip(prediction.predictions, prediction.label_ids):
        for index, label in enumerate(labels):
            if label != -100:
                expected.append(LABELS[label])
                predicted.append(LABELS[int(np.argmax(logits[index]))])
    report = classification_report(expected, predicted, labels=LABELS, zero_division=0, output_dict=True)
    matrix = confusion_matrix(expected, predicted, labels=LABELS).tolist()
    result = {"status": "evaluated", "split": "official NCBI test", "metrics": metrics, "classification_report": report, "confusion_matrix": {"labels": LABELS, "values": matrix}}
    args.model_dir.mkdir(parents=True, exist_ok=True)
    (args.model_dir / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    for example_index in range(min(5, len(test))):
        row = test[example_index]
        print("\nINPUT:", " ".join(row["tokens"]))
        print("EXPECTED:", row["ner_tags"])
        one = make_tokenized(test.select([example_index]), tokenizer, tokenizer.model_max_length if tokenizer.model_max_length < 10000 else 512)
        one_prediction = trainer.predict(one).predictions[0]
        one_labels = [LABELS[int(np.argmax(one_prediction[index]))] for index, label in enumerate(one["labels"][0]) if label != -100]
        print("PREDICTED:", one_labels)


if __name__ == "__main__":
    main()
