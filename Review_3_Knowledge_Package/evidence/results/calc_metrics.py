def levenshtein(s1, s2):
    if len(s1) < len(s2):
        return levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

ground_truth = {
    "Patient Information": """Patient Name N Viswa Vardhan Reddy
Patient ID TEST-P001
Report ID TEST-RPT-001
Date of Report 26 September 2026
Age / Sex 22 years / Male""",
    "Clinical Summary": """Clinical Summary
This synthetic report is designed to test a document-processing application. The fictional patient presents with a history suggestive of hypertension and type 2 diabetes mellitus. The report also records hyperlipidemia and obesity as additional clinical entities for natural-language processing tests.""",
    "Presenting Complaints": """Presenting Complaints
The patient reports intermittent fatigue, increased thirst, and occasional headaches over the previous three weeks. No acute chest pain or shortness of breath is reported.""",
    "Medical History": """Medical History
Known conditions documented in this synthetic record include essential hypertension, type 2 diabetes mellitus, hyperlipidemia, and obesity. There is no documented history of chronic kidney disease, myocardial infarction, or stroke in this fictional report.""",
    "Examination": """Examination
Blood Pressure 148/94 mmHg
Heart Rate 82 bpm
Temperature 98.4 °F
BMI 29.8 kg/m²
General Examination Alert and oriented; no acute distress""",
    "Laboratory Results": """Laboratory Results
Test Result Reference / Note
Fasting Blood Glucose 142 mg/dL Elevated
HbA1c 7.4% Elevated
Total Cholesterol 226 mg/dL Elevated
LDL Cholesterol 148 mg/dL Elevated
HDL Cholesterol 43 mg/dL Within expected range
Triglycerides 176 mg/dL Elevated
Serum Creatinine 0.9 mg/dL Within expected range""",
    "Assessment (Page 1)": """Assessment
1. Essential hypertension.
2. Type 2 diabetes mellitus with suboptimal glycemic control.""",
    "Assessment (Page 2)": """3. Hyperlipidemia.
4. Obesity.""",
    "Plan": """Plan
This section is intentionally synthetic and is included only to create realistic text for application testing. A real clinical assessment, diagnosis, or treatment plan should be made by a qualified healthcare professional."""
}

extracted = {
    "Patient Information": """Patient Name N Viswa Vardhan Reddy
Patient ID TEST-P001
Report ID TEST-RPT-001
Date of Report 26 September 2026
Age / Sex 22 years / Male""",
    "Clinical Summary": """Clinical Summary
This synthetic report is designed to test a document-processing application. The fictional patient presents with a
history suggestive of hypertension and type 2 diabetes mellitus. The report also records hyperlipidemia and obesity
as additional clinical entities for natural-language processing tests.""",
    "Presenting Complaints": """Presenting Complaints
The patient reports intermittent fatigue, increased thirst, and occasional headaches over the previous three weeks.
No acute chest pain or shortness of breath is reported.""",
    "Medical History": """Medical History
Known conditions documented in this synthetic record include essential hypertension, type 2 diabetes mellitus,
hyperlipidemia, and obesity. There is no documented history of chronic kidney disease, myocardial infarction, or
stroke in this fictional report.""",
    "Examination": """Examination
Blood Pressure 148/94 mmHg
Heart Rate 82 bpm
Temperature 98.4 °F
BMI 29.8 kg/m²
General Examination Alert and oriented; no acute distress""",
    "Laboratory Results": """Laboratory Results
Test Result Reference / Note
Fasting Blood Glucose 142 mg/dL Elevated
HbA1c 7.4% Elevated
Total Cholesterol 226 mg/dL Elevated
LDL Cholesterol 148 mg/dL Elevated
HDL Cholesterol 43 mg/dL Within expected range
Triglycerides 176 mg/dL Elevated
Serum Creatinine 0.9 mg/dL Within expected range""",
    "Assessment (Page 1)": """Assessment
1. Essential hypertension.
2. Type 2 diabetes mellitus with suboptimal glycemic control.""",
    "Assessment (Page 2)": """3. Hyperlipidemia.
4. Obesity.""",
    "Plan": """Plan
This section is intentionally synthetic and is included only to create realistic text for application testing. A real
clinical assessment, diagnosis, or treatment plan should be made by a qualified healthcare professional."""
}

def norm_str(s):
    return " ".join(s.split())

total_ref_chars = 0
total_char_dist = 0
total_ref_words = 0
total_word_dist = 0

print("=== PER SECTION CER / WER ===")
for sec, ref in ground_truth.items():
    hyp = extracted.get(sec, "")
    ref_n = norm_str(ref)
    hyp_n = norm_str(hyp)
    
    cdist = levenshtein(ref_n, hyp_n)
    cer = cdist / max(1, len(ref_n))
    
    ref_words = ref_n.split()
    hyp_words = hyp_n.split()
    wdist = levenshtein(ref_words, hyp_words)
    wer = wdist / max(1, len(ref_words))
    
    total_ref_chars += len(ref_n)
    total_char_dist += cdist
    total_ref_words += len(ref_words)
    total_word_dist += wdist
    
    print(f"{sec:25}: CER = {cer*100:5.2f}% ({cdist}/{len(ref_n)}), WER = {wer*100:5.2f}% ({wdist}/{len(ref_words)})")

overall_cer = total_char_dist / total_ref_chars
overall_wer = total_word_dist / total_ref_words
print(f"\nOVERALL: CER = {overall_cer*100:5.2f}%, WER = {overall_wer*100:5.2f}%")
print(f"Overall Accuracy: {(1 - overall_cer)*100:5.2f}% Character, {(1 - overall_wer)*100:5.2f}% Word")
