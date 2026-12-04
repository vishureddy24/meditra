"""
MediTra AI — Supervised DDI Mechanism Classifier Training and Evaluation
Adheres strictly to clinical ML best practices:
  1. Train (70%) / Val (15%) / Held-out Test (15%) split.
  2. No data leakage: unique canonical pairs prevent reverse/duplicate pair leakage.
  3. Preprocessing (TF-IDF) fit solely on Training split.
  4. Class-imbalance addressed via balanced loss weighting on train data only.
  5. Empirical comparison against Majority and Stratified Baselines.
  6. Final evaluation on held-out test split with Precision, Recall, F1, and Confusion Matrix.
  7. Artifacts and evaluation report saved to backend/models/medication_safety/.
"""

import os
import json
import sqlite3
import joblib
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    accuracy_score
)

DB_PATH = r"C:\Users\vishu\Downloads\mediTra\backend\data\processed\medication_safety.db"
MODEL_DIR = r"C:\Users\vishu\Downloads\mediTra\backend\models\medication_safety"

def load_canonical_ddi_data():
    """Loads all unique canonical DDI records from SQLite."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT drug_min, drug_max, mechanism, description FROM ddi_interactions")
    rows = cur.fetchall()
    conn.close()

    texts = [r[3] for r in rows]
    labels = [r[2] for r in rows]
    pairs = [f"{r[0]}|||{r[1]}" for r in rows]

    return texts, labels, pairs

def main():
    os.makedirs(MODEL_DIR, exist_ok=True)
    print("=== MediTra AI DDI Mechanism Model Training & Evaluation ===")

    texts, labels, pairs = load_canonical_ddi_data()
    total_samples = len(texts)
    print(f"Total canonical interaction pairs loaded: {total_samples}")

    # Unique classes
    classes = sorted(list(set(labels)))
    label_to_id = {cls_name: idx for idx, cls_name in enumerate(classes)}
    id_to_label = {idx: cls_name for idx, cls_name in enumerate(classes)}
    y = np.array([label_to_id[l] for l in labels])

    print(f"Number of mechanism classes: {len(classes)}")
    for cls_name, idx in label_to_id.items():
        count = sum(1 for l in labels if l == cls_name)
        print(f"  [{idx}] {cls_name}: {count} ({round(count/total_samples*100, 2)}%)")

    # Step 1: Split data into Train (70%), Val (15%), Held-out Test (15%)
    # Stratified by mechanism class, fixed random seed for reproducibility
    X_train_raw, X_temp, y_train, y_temp = train_test_split(
        texts, y, test_size=0.30, random_state=42, stratify=y
    )
    X_val_raw, X_test_raw, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.50, random_state=42, stratify=y_temp
    )

    print(f"\nData Splits:")
    print(f"  Train samples: {len(X_train_raw)} ({round(len(X_train_raw)/total_samples*100, 1)}%)")
    print(f"  Validation samples: {len(X_val_raw)} ({round(len(X_val_raw)/total_samples*100, 1)}%)")
    print(f"  Test samples: {len(X_test_raw)} ({round(len(X_test_raw)/total_samples*100, 1)}%)")

    # Step 2: Fit Feature Extractor ONLY on Train split
    print("\nFitting TF-IDF vectorizer on training split only...")
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=12000,
        sublinear_tf=True,
        strip_accents="unicode",
        lowercase=True,
        stop_words="english"
    )
    X_train = vectorizer.fit_transform(X_train_raw)
    X_val = vectorizer.transform(X_val_raw)
    X_test = vectorizer.transform(X_test_raw)
    print(f"Vocabulary size: {len(vectorizer.vocabulary_)}")

    # Step 3: Establish Baselines
    print("\n--- Evaluating Baselines on Validation Set ---")
    # Baseline 1: Majority Class
    maj_dummy = DummyClassifier(strategy="most_frequent")
    maj_dummy.fit(X_train, y_train)
    y_val_maj = maj_dummy.predict(X_val)
    maj_acc = accuracy_score(y_val, y_val_maj)
    maj_f1_macro = f1_score(y_val, y_val_maj, average="macro", zero_division=0)
    maj_f1_weighted = f1_score(y_val, y_val_maj, average="weighted", zero_division=0)
    print(f"Majority Baseline    - Acc: {maj_acc:.4f}, Macro-F1: {maj_f1_macro:.4f}, Weighted-F1: {maj_f1_weighted:.4f}")

    # Baseline 2: Stratified Random
    strat_dummy = DummyClassifier(strategy="stratified", random_state=42)
    strat_dummy.fit(X_train, y_train)
    y_val_strat = strat_dummy.predict(X_val)
    strat_acc = accuracy_score(y_val, y_val_strat)
    strat_f1_macro = f1_score(y_val, y_val_strat, average="macro", zero_division=0)
    strat_f1_weighted = f1_score(y_val, y_val_strat, average="weighted", zero_division=0)
    print(f"Stratified Baseline  - Acc: {strat_acc:.4f}, Macro-F1: {strat_f1_macro:.4f}, Weighted-F1: {strat_f1_weighted:.4f}")

    # Step 4: Train Primary Model (Logistic Regression with class_weight='balanced')
    print("\n--- Training Multinomial Logistic Regression ---")
    model = LogisticRegression(
        C=2.0,
        class_weight="balanced",
        max_iter=500,
        random_state=42,
        solver="lbfgs"
    )
    model.fit(X_train, y_train)

    # Validation Set Check
    y_val_pred = model.predict(X_val)
    val_acc = accuracy_score(y_val, y_val_pred)
    val_macro_f1 = f1_score(y_val, y_val_pred, average="macro", zero_division=0)
    val_weighted_f1 = f1_score(y_val, y_val_pred, average="weighted", zero_division=0)
    print(f"Validation Evaluation - Acc: {val_acc:.4f}, Macro-F1: {val_macro_f1:.4f}, Weighted-F1: {val_weighted_f1:.4f}")

    # Step 5: Final Evaluation on Held-out Test Set (Run ONCE)
    print("\n--- Final Evaluation on Held-Out Test Set ---")
    y_test_pred = model.predict(X_test)

    test_acc = accuracy_score(y_test, y_test_pred)
    test_macro_prec = precision_score(y_test, y_test_pred, average="macro", zero_division=0)
    test_macro_rec = recall_score(y_test, y_test_pred, average="macro", zero_division=0)
    test_macro_f1 = f1_score(y_test, y_test_pred, average="macro", zero_division=0)
    test_weighted_f1 = f1_score(y_test, y_test_pred, average="weighted", zero_division=0)

    print(f"Test Accuracy:         {test_acc:.4f}")
    print(f"Test Macro Precision:  {test_macro_prec:.4f}")
    print(f"Test Macro Recall:     {test_macro_rec:.4f}")
    print(f"Test Macro F1:         {test_macro_f1:.4f}")
    print(f"Test Weighted F1:      {test_weighted_f1:.4f}")

    # Per-class report
    target_names = [classes[i] for i in range(len(classes))]
    cls_report_dict = classification_report(
        y_test, y_test_pred, target_names=target_names, output_dict=True, zero_division=0
    )
    print("\nDetailed Test Classification Report:")
    print(classification_report(y_test, y_test_pred, target_names=target_names, zero_division=0))

    cm = confusion_matrix(y_test, y_test_pred)
    print("Confusion Matrix:")
    print(cm)

    # Step 6: Save Model Artifacts
    vectorizer_path = os.path.join(MODEL_DIR, "ddi_vectorizer.joblib")
    classifier_path = os.path.join(MODEL_DIR, "ddi_classifier.joblib")
    label_mapping_path = os.path.join(MODEL_DIR, "ddi_label_mapping.json")
    evaluation_report_path = os.path.join(MODEL_DIR, "ddi_evaluation_report.json")

    joblib.dump(vectorizer, vectorizer_path)
    joblib.dump(model, classifier_path)

    with open(label_mapping_path, "w", encoding="utf-8") as f:
        json.dump({
            "classes": classes,
            "label_to_id": label_to_id,
            "id_to_label": id_to_label
        }, f, indent=2)

    eval_report = {
        "model_architecture": "TF-IDF (12000 features, 1-2 ngrams) + Multinomial Logistic Regression (C=2.0, balanced)",
        "dataset_samples": total_samples,
        "split_counts": {
            "train": len(X_train_raw),
            "validation": len(X_val_raw),
            "test": len(X_test_raw)
        },
        "baselines_val": {
            "majority_class": {"accuracy": round(maj_acc, 4), "macro_f1": round(maj_f1_macro, 4), "weighted_f1": round(maj_f1_weighted, 4)},
            "stratified_random": {"accuracy": round(strat_acc, 4), "macro_f1": round(strat_f1_macro, 4), "weighted_f1": round(strat_f1_weighted, 4)}
        },
        "validation_metrics": {
            "accuracy": round(val_acc, 4),
            "macro_f1": round(val_macro_f1, 4),
            "weighted_f1": round(val_weighted_f1, 4)
        },
        "test_metrics": {
            "accuracy": round(test_acc, 4),
            "macro_precision": round(test_macro_prec, 4),
            "macro_recall": round(test_macro_rec, 4),
            "macro_f1": round(test_macro_f1, 4),
            "weighted_f1": round(test_weighted_f1, 4)
        },
        "per_class_metrics": {
            k: {
                "precision": round(v.get("precision", 0), 4),
                "recall": round(v.get("recall", 0), 4),
                "f1_score": round(v.get("f1-score", 0), 4),
                "support": v.get("support", 0)
            }
            for k, v in cls_report_dict.items() if isinstance(v, dict)
        },
        "confusion_matrix": cm.tolist()
    }

    with open(evaluation_report_path, "w", encoding="utf-8") as f:
        json.dump(eval_report, f, indent=2)

    print(f"\nArtifacts successfully saved:")
    print(f"  - Vectorizer: {vectorizer_path}")
    print(f"  - Classifier: {classifier_path}")
    print(f"  - Label Mapping: {label_mapping_path}")
    print(f"  - Evaluation Report: {evaluation_report_path}")

if __name__ == "__main__":
    main()
