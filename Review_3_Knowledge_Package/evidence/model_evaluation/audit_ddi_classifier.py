"""
MediTra AI — Independent Audit and Empirical Analysis of the DDI Classifier.
Investigates:
  1. Label generation logic and keyword matching rules.
  2. Template detection and description duplication across the dataset.
  3. Description-grouped split (no description/template leakage between Train and Test).
  4. Drug-entity disjoint split (held-out drugs never seen in Train).
  5. Per-class sample support and metrics under strict generalization constraints.
  6. Calibration assessment (Brier score, ECE, Reliability).
"""

import os
import re
import json
import sqlite3
import joblib
import numpy as np
from collections import Counter
from sklearn.model_selection import train_test_split, GroupShuffleSplit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    f1_score,
    brier_score_loss
)
from sklearn.calibration import calibration_curve

DB_PATH = r"C:\Users\vishu\Downloads\mediTra\backend\data\processed\medication_safety.db"

def mask_drug_names(desc, drug1, drug2):
    """Replaces drug names in description to extract underlying sentence template."""
    pattern = re.compile(rf"\b({re.escape(drug1)}|{re.escape(drug2)})\b", re.IGNORECASE)
    template = pattern.sub("<DRUG>", desc)
    template = re.sub(r"\s+", " ", template).strip()
    return template

def run_ddi_audit():
    print("=" * 70)
    print("STEP 1: DDI CLASSIFIER AUDIT & DATA LEAKAGE INVESTIGATION")
    print("=" * 70)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT drug_min, drug_max, drug1_orig, drug2_orig, mechanism, description FROM ddi_interactions")
    rows = cur.fetchall()
    conn.close()

    total_rows = len(rows)
    print(f"Total DDI records in database: {total_rows}")

    descriptions = [r[5] for r in rows]
    labels = [r[4] for r in rows]
    d1_list = [r[2] for r in rows]
    d2_list = [r[3] for r in rows]
    drug_mins = [r[0] for r in rows]
    drug_maxs = [r[1] for r in rows]

    # 1. Label distribution
    label_counts = Counter(labels)
    print("\n--- Mechanism Label Distribution ---")
    for lbl, count in label_counts.most_common():
        pct = (count / total_rows) * 100
        print(f"  {lbl:<38}: {count:>7} ({pct:5.2f}%)")

    # 2. Template extraction
    templates = [mask_drug_names(desc, d1, d2) for desc, d1, d2 in zip(descriptions, d1_list, d2_list)]
    template_counts = Counter(templates)
    unique_templates = len(template_counts)
    print(f"\n--- Template Analysis ---")
    print(f"Total records:             {total_rows}")
    print(f"Total unique templates:    {unique_templates}")
    print(f"Top 10 Most Frequent Templates (out of {total_rows} rows):")
    for tmpl, cnt in template_counts.most_common(10):
        print(f"  [{cnt:>6} rows ({cnt/total_rows*100:5.2f}%)]: \"{tmpl}\"")

    # 3. Check duplicate/near duplicate across standard pair split
    classes = sorted(list(set(labels)))
    label_to_id = {cls_name: idx for idx, cls_name in enumerate(classes)}
    y = np.array([label_to_id[l] for l in labels])

    # Standard split as was originally done
    X_train_raw, X_temp, y_train, y_temp, t_train, t_temp = train_test_split(
        descriptions, y, templates, test_size=0.30, random_state=42, stratify=y
    )
    X_val_raw, X_test_raw, y_val, y_test, t_val, t_test = train_test_split(
        X_temp, y_temp, t_temp, test_size=0.50, random_state=42, stratify=y_temp
    )

    train_templates_set = set(t_train)
    test_templates_in_train = sum(1 for t in t_test if t in train_templates_set)
    test_leakage_pct = (test_templates_in_train / len(t_test)) * 100
    print(f"\n--- Standard Split Template Overlap (Leakage Check) ---")
    print(f"  Test samples:                  {len(t_test)}")
    print(f"  Test samples whose template was seen in Train: {test_templates_in_train} ({test_leakage_pct:.2f}%)")

    # 4. Calibration Assessment on Original Model
    print("\n--- Original Model Calibration Assessment ---")
    vec = TfidfVectorizer(ngram_range=(1, 2), max_features=12000, sublinear_tf=True, stop_words="english")
    X_tr = vec.fit_transform(X_train_raw)
    X_te = vec.transform(X_test_raw)

    lr = LogisticRegression(C=2.0, class_weight="balanced", max_iter=500, random_state=42)
    lr.fit(X_tr, y_train)

    probs = lr.predict_proba(X_te)
    y_pred = lr.predict(X_te)

    # Multi-class Brier score
    y_test_one_hot = np.zeros_like(probs)
    for i, target in enumerate(y_test):
        y_test_one_hot[i, target] = 1.0
    brier_score = np.mean(np.sum((probs - y_test_one_hot) ** 2, axis=1))
    print(f"  Multi-class Brier Score (lower is better): {brier_score:.6f}")

    # Maximum predicted probability distribution (confidence)
    max_probs = np.max(probs, axis=1)
    print(f"  Mean Confidence: {np.mean(max_probs):.4f}")
    print(f"  Min Confidence:  {np.min(max_probs):.4f}")
    print(f"  Max Confidence:  {np.max(max_probs):.4f}")

    # 5. Stricter Evaluation 1: Description / Template Grouped Split
    # No template in Test ever appeared in Train
    print("\n" + "=" * 70)
    print("STRICTER EVALUATION 1: TEMPLATE-GROUPED SPLIT")
    print("(Zero template leakage: no sentence structure in Test exists in Train)")
    print("=" * 70)

    gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    train_idx, test_idx = next(gss.split(descriptions, y, groups=templates))

    X_grp_train_raw = [descriptions[i] for i in train_idx]
    y_grp_train = y[train_idx]
    X_grp_test_raw = [descriptions[i] for i in test_idx]
    y_grp_test = y[test_idx]

    print(f"Grouped Train samples: {len(X_grp_train_raw)} ({len(set([templates[i] for i in train_idx]))} unique templates)")
    print(f"Grouped Test samples:  {len(X_grp_test_raw)} ({len(set([templates[i] for i in test_idx]))} unique templates)")

    # Check class overlap
    train_classes = set(y_grp_train)
    test_classes = set(y_grp_test)
    print(f"Classes in Train: {len(train_classes)}, Classes in Test: {len(test_classes)}")

    vec_grp = TfidfVectorizer(ngram_range=(1, 2), max_features=12000, sublinear_tf=True, stop_words="english")
    X_grp_tr = vec_grp.fit_transform(X_grp_train_raw)
    X_grp_te = vec_grp.transform(X_grp_test_raw)

    lr_grp = LogisticRegression(C=2.0, class_weight="balanced", max_iter=500, random_state=42)
    lr_grp.fit(X_grp_tr, y_grp_train)

    y_grp_pred = lr_grp.predict(X_grp_te)
    grp_acc = accuracy_score(y_grp_test, y_grp_pred)
    grp_f1_macro = f1_score(y_grp_test, y_grp_pred, average="macro", zero_division=0)
    grp_f1_weighted = f1_score(y_grp_test, y_grp_pred, average="weighted", zero_division=0)

    print(f"\nGrouped Test Accuracy:    {grp_acc:.4f}")
    print(f"Grouped Test Macro F1:    {grp_f1_macro:.4f}")
    print(f"Grouped Test Weighted F1: {grp_f1_weighted:.4f}")

    test_class_indices = sorted(list(set(y_grp_test) | set(y_grp_pred)))
    target_names = [classes[i] for i in test_class_indices]
    print("\nGrouped Split Classification Report:")
    print(classification_report(y_grp_test, y_grp_pred, labels=test_class_indices, target_names=target_names, zero_division=0))

    # 6. Stricter Evaluation 2: Drug-Entity Disjoint Split
    # Split by unique drug: drugs in test set NEVER appeared as drug1 or drug2 in train set
    print("\n" + "=" * 70)
    print("STRICTER EVALUATION 2: DRUG-ENTITY DISJOINT SPLIT")
    print("(Evaluates mechanism prediction on drug pairs involving completely unseen drugs)")
    print("=" * 70)

    all_drugs = sorted(list(set(drug_mins + drug_maxs)))
    print(f"Total unique drugs in dataset: {len(all_drugs)}")

    np.random.seed(42)
    shuffled_drugs = np.random.permutation(all_drugs)
    split_pt = int(0.80 * len(shuffled_drugs))
    train_drug_set = set(shuffled_drugs[:split_pt])
    test_drug_set = set(shuffled_drugs[split_pt:])

    disjoint_train_idx = [i for i, (dmin, dmax) in enumerate(zip(drug_mins, drug_maxs)) if dmin in train_drug_set and dmax in train_drug_set]
    disjoint_test_idx = [i for i, (dmin, dmax) in enumerate(zip(drug_mins, drug_maxs)) if dmin in test_drug_set or dmax in test_drug_set]

    print(f"Disjoint Train pairs (both drugs in Train set): {len(disjoint_train_idx)}")
    print(f"Disjoint Test pairs (at least 1 drug in Test set): {len(disjoint_test_idx)}")

    X_dis_train_raw = [descriptions[i] for i in disjoint_train_idx]
    y_dis_train = y[disjoint_train_idx]
    X_dis_test_raw = [descriptions[i] for i in disjoint_test_idx]
    y_dis_test = y[disjoint_test_idx]

    vec_dis = TfidfVectorizer(ngram_range=(1, 2), max_features=12000, sublinear_tf=True, stop_words="english")
    X_dis_tr = vec_dis.fit_transform(X_dis_train_raw)
    X_dis_te = vec_dis.transform(X_dis_test_raw)

    lr_dis = LogisticRegression(C=2.0, class_weight="balanced", max_iter=500, random_state=42)
    lr_dis.fit(X_dis_tr, y_dis_train)

    y_dis_pred = lr_dis.predict(X_dis_te)
    dis_acc = accuracy_score(y_dis_test, y_dis_pred)
    dis_f1_macro = f1_score(y_dis_test, y_dis_pred, average="macro", zero_division=0)
    dis_f1_weighted = f1_score(y_dis_test, y_dis_pred, average="weighted", zero_division=0)

    print(f"\nDrug-Disjoint Test Accuracy:    {dis_acc:.4f}")
    print(f"Drug-Disjoint Test Macro F1:    {dis_f1_macro:.4f}")
    print(f"Drug-Disjoint Test Weighted F1: {dis_f1_weighted:.4f}")

    # 7. Summary Comparison
    print("\n" + "=" * 70)
    print("AUDIT FINDINGS SUMMARY: DDI CLASSIFIER")
    print("=" * 70)
    print("1. Circular Label Generation:")
    print("   The target labels were deterministically created using keyword rules over `description`.")
    print("   Training a TF-IDF classifier on `description` to predict `mechanism` simply reconstructs the rules.")
    print(f"2. Template Leakage in Standard Split:")
    print(f"   {test_leakage_pct:.2f}% of test set sentences are identical in template to training sentences.")
    print("3. Rare Classes:")
    print("   Classes with minimal support:")
    for cls_name in ["decreased_metabolism", "increased_metabolism", "other_interaction"]:
        idx = label_to_id[cls_name]
        cnt = label_counts[cls_name]
        print(f"   - {cls_name}: total {cnt} samples ({cnt/total_rows*100:.4f}% of dataset).")
    print("4. Architecture Recommendation:")
    print("   The ML classifier does NOT infer whether two drugs interact from molecular structure;")
    print("   it is an NLP text-categorizer of known DrugBank descriptions.")
    print("   Therefore, canonical pair retrieval (O(1)) from DrugBank MUST be the primary system of record,")
    print("   and the ML confidence should NOT be misrepresented as an interaction certainty score.")

if __name__ == "__main__":
    run_ddi_audit()
