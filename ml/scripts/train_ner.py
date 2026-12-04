"""Fine-tune Bio_ClinicalBERT on prepared NCBI Disease BIO data."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import numpy as np
from datasets import load_dataset
from seqeval.metrics import accuracy_score, f1_score, precision_score, recall_score
from transformers import (AutoModelForTokenClassification, AutoTokenizer, DataCollatorForTokenClassification,
                          Trainer, TrainingArguments)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_ncbi import LABEL_TO_ID

LABELS = ["O", "B-DISEASE", "I-DISEASE"]
MODEL_NAME = "emilyalsentzer/Bio_ClinicalBERT"


def make_tokenized(dataset, tokenizer, max_length: int):
    def tokenize(batch):
        encoded = tokenizer(batch["tokens"], is_split_into_words=True, truncation=True, max_length=max_length)
        aligned = []
        for batch_index, word_labels in enumerate(batch["ner_tag_ids"]):
            word_ids = encoded.word_ids(batch_index=batch_index)
            previous_word = None
            labels = []
            for word_id in word_ids:
                if word_id is None:
                    labels.append(-100)
                elif word_id != previous_word:
                    labels.append(word_labels[word_id])
                else:
                    # Only the first subword is scored; this avoids over-weighting long words.
                    labels.append(-100)
                previous_word = word_id
            aligned.append(labels)
        encoded["labels"] = aligned
        return encoded
    return dataset.map(tokenize, batched=True, remove_columns=dataset.column_names)


def compute_metrics(eval_prediction):
    logits, label_ids = eval_prediction
    predictions = np.argmax(logits, axis=-1)
    true_sequences, predicted_sequences = [], []
    for predicted, expected in zip(predictions, label_ids):
        true_sequences.append([LABELS[label] for label in expected if label != -100])
        predicted_sequences.append([LABELS[predicted[index]] for index, label in enumerate(expected) if label != -100])
    return {
        "precision": precision_score(true_sequences, predicted_sequences),
        "recall": recall_score(true_sequences, predicted_sequences),
        "f1": f1_score(true_sequences, predicted_sequences),
        "accuracy": accuracy_score(true_sequences, predicted_sequences),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("ml/processed_data/ncbi_disease"))
    parser.add_argument("--output-dir", type=Path, default=Path("ml/models/medical_ner"))
    parser.add_argument("--model-name", default=MODEL_NAME)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=5e-5)
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--max-length", type=int, default=512)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    files = {split: str(args.data_dir / f"{split}.jsonl") for split in ("train", "development", "test")}
    dataset = load_dataset("json", data_files=files)
    tokenizer = AutoTokenizer.from_pretrained(args.model_name, use_fast=True)
    tokenized = {split: make_tokenized(dataset[split], tokenizer, args.max_length) for split in dataset}
    model = AutoModelForTokenClassification.from_pretrained(
        args.model_name, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=LABEL_TO_ID
    )
    training_args = TrainingArguments(
        output_dir=str(args.output_dir),
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        num_train_epochs=args.epochs,
        weight_decay=args.weight_decay,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="f1",
        greater_is_better=True,
        seed=args.seed,
        fp16=False,
        report_to=[],
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["development"],
        tokenizer=tokenizer,
        data_collator=DataCollatorForTokenClassification(tokenizer),
        compute_metrics=compute_metrics,
    )
    trainer.train()
    print("validation:", trainer.evaluate(tokenized["development"]))
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    print(f"saved model: {args.output_dir}")


if __name__ == "__main__":
    main()
