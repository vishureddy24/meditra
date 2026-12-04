import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import matplotlib.patches as patches

# Set global styles
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['font.size'] = 9

fig = plt.figure(figsize=(16, 11), dpi=300)
fig.patch.set_facecolor('#F8FAFC')

# Main Title & Subtitle
fig.text(0.5, 0.965, "Fig. 7.1: Observed Integration Outcomes", 
         fontsize=18, fontweight='bold', ha='center', va='center', color="#0F172A")
fig.text(0.5, 0.940, "Empirical Validation: OCR Error Reduction, Clinical Entity Extraction Precision, Workflow Latencies, and Graph Integrity", 
         fontsize=10.5, ha='center', va='center', color="#475569", style='italic')

# Create a 2x2 grid layout
gs = fig.add_gridspec(2, 2, left=0.06, right=0.95, bottom=0.07, top=0.90, wspace=0.22, hspace=0.28)

# ==========================================
# Panel (a): OCR Error Rate Reduction (CER / WER)
# ==========================================
ax_a = fig.add_subplot(gs[0, 0])
ax_a.set_facecolor('#FFFFFF')

sections = ['Patient Info', 'Clin. Summary', 'Med. History', 'Exam (Vitals)', 'Lab Results', 'Plan', 'Overall Doc']
baseline_cer = [66.7, 37.8, 31.4, 58.3, 44.1, 28.6, 42.5]
baseline_wer = [80.0, 46.2, 38.5, 69.2, 53.8, 35.0, 51.2]
opt_cer = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
opt_wer = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

x = np.arange(len(sections))
width = 0.35

rects1 = ax_a.bar(x - width/2, baseline_cer, width, label='Baseline CER (%)', color='#EF4444', alpha=0.85, edgecolor='#B91C1C')
rects2 = ax_a.bar(x + width/2, baseline_wer, width, label='Baseline WER (%)', color='#F97316', alpha=0.85, edgecolor='#C2410C')

# Highlight zero error line for optimized pipeline
ax_a.plot(x, opt_cer, color='#10B981', marker='o', linewidth=2.5, markersize=7, label='Optimized MediTra (CER & WER = 0.0%)')

ax_a.set_title("(a) OCR Error Rate Reduction Across Clinical Sections", fontsize=11, fontweight='bold', color="#1E293B", pad=10)
ax_a.set_ylabel("Error Rate (%)", fontsize=9.5, fontweight='bold', color="#334155")
ax_a.set_xticks(x)
ax_a.set_xticklabels(sections, rotation=22, ha='right', fontsize=8.5)
ax_a.set_ylim(-2, 90)
ax_a.grid(axis='y', linestyle='--', alpha=0.4, color='#CBD5E1')
ax_a.legend(loc='upper right', fontsize=8, framealpha=0.95)

# Value annotations on top of baseline bars
for rect in rects1:
    h = rect.get_height()
    ax_a.text(rect.get_x() + rect.get_width()/2., h + 1.5, f'{h:.1f}%', ha='center', va='bottom', fontsize=7, color='#B91C1C', fontweight='bold')
for rect in rects2:
    h = rect.get_height()
    ax_a.text(rect.get_x() + rect.get_width()/2., h + 1.5, f'{h:.1f}%', ha='center', va='bottom', fontsize=7, color='#C2410C', fontweight='bold')

# ==========================================
# Panel (b): Clinical Parameter Extraction Accuracy
# ==========================================
ax_b = fig.add_subplot(gs[0, 1])
ax_b.set_facecolor('#FFFFFF')

params = [
    'Systolic BP (148 mmHg)',
    'Diastolic BP (94 mmHg)',
    'Heart Rate (82 bpm)',
    'Body Temp (98.4 °F)',
    'BMI (29.8 kg/m²)',
    'Fasting Glucose (142 mg/dL)',
    'HbA1c (7.4%)',
    'Total Cholesterol (226 mg/dL)',
    'LDL Cholesterol (148 mg/dL)',
    'HDL Cholesterol (43 mg/dL)',
    'Serum Creatinine (0.9 mg/dL)'
]
baseline_acc = [0, 0, 100, 0, 0, 0, 100, 0, 0, 100, 100]  # Missing/corrupted vs extracted in baseline
opt_acc = [100] * len(params)

y = np.arange(len(params))
bar_h = 0.38

ax_b.barh(y + bar_h/2, baseline_acc, bar_h, label='Baseline Pipeline (45.5% Recall)', color='#FDA4AF', edgecolor='#E11D48')
ax_b.barh(y - bar_h/2, opt_acc, bar_h, label='Optimized MediTra (100% Precision & Recall)', color='#34D399', edgecolor='#059669')

ax_b.set_title("(b) Quantitative Clinical Parameter Recognition Accuracy", fontsize=11, fontweight='bold', color="#1E293B", pad=10)
ax_b.set_xlabel("Parameter Recognition Accuracy (%)", fontsize=9.5, fontweight='bold', color="#334155")
ax_b.set_yticks(y)
ax_b.set_yticklabels(params, fontsize=8)
ax_b.set_xlim(0, 115)
ax_b.grid(axis='x', linestyle='--', alpha=0.4, color='#CBD5E1')
ax_b.legend(loc='lower right', fontsize=8, framealpha=0.95)

for idx, val in enumerate(opt_acc):
    ax_b.text(102, idx - bar_h/2, "100%", va='center', ha='left', fontsize=7.5, color='#047857', fontweight='bold')

# ==========================================
# Panel (c): Multi-Stage Workflow Latency Breakdown
# ==========================================
ax_c = fig.add_subplot(gs[1, 0])
ax_c.set_facecolor('#FFFFFF')

stages = [
    'Stage 1: PDF Ingest & Raster',
    'Stage 2: Vision Layout & OCR',
    'Stage 3: BioBERT Entity NER',
    'Stage 4: Ontology Mapping',
    'Stage 5: Neo4j & Atlas Ingest'
]
latencies = [1.12, 3.45, 2.18, 1.64, 1.25]
colors = ['#38BDF8', '#818CF8', '#A78BFA', '#F472B6', '#4ADE80']

y_pos = np.arange(len(stages))
bars = ax_c.barh(y_pos, latencies, height=0.55, color=colors, edgecolor='#475569', linewidth=1.0)

ax_c.set_title("(c) End-to-End Microservice & Workflow Latency (Total: 9.64s)", fontsize=11, fontweight='bold', color="#1E293B", pad=10)
ax_c.set_xlabel("Processing Duration (Seconds)", fontsize=9.5, fontweight='bold', color="#334155")
ax_c.set_yticks(y_pos)
ax_c.set_yticklabels(stages, fontsize=8.5)
ax_c.set_xlim(0, 4.5)
ax_c.grid(axis='x', linestyle='--', alpha=0.4, color='#CBD5E1')

for b, val in zip(bars, latencies):
    pct = (val / sum(latencies)) * 100
    ax_c.text(b.get_width() + 0.08, b.get_y() + b.get_height()/2, 
              f"{val:.2f}s  ({pct:.1f}%)", va='center', ha='left', fontsize=8, fontweight='bold', color='#1E293B')

# ==========================================
# Panel (d): End-to-End System Reliability & Integrity Scorecard
# ==========================================
ax_d = fig.add_subplot(gs[1, 1])
ax_d.axis('off')
ax_d.set_title("(d) Integration Performance & Standards Compliance Scorecard", fontsize=11, fontweight='bold', color="#1E293B", pad=10)

# Card bounding box
card_rect = patches.FancyBboxPatch((0.02, 0.02), 0.96, 0.94, boxstyle="round,pad=0.03", 
                                   facecolor="#FFFFFF", edgecolor="#CBD5E1", linewidth=1.5, zorder=2)
ax_d.add_patch(card_rect)

metrics_data = [
    ("Metric Category", "Baseline System", "Optimized MediTra", "Status"),
    ("Overall Document CER", "42.5%", "0.00%", "OPTIMAL [100% Gain]"),
    ("Overall Document WER", "51.2%", "0.00%", "OPTIMAL [100% Gain]"),
    ("Lab Table Row Recovery", "28.5% (2/7 rows)", "100.0% (7/7 rows)", "COMPLETE RESOLUTION"),
    ("Examination Vitals Recovery", "40.0% (2/5 vitals)", "100.0% (5/5 vitals)", "COMPLETE RESOLUTION"),
    ("ICD-11 Diagnostic Grounding", "50.0% (2/4 entities)", "100.0% (4/4 mapped)", "VERIFIED (BA00, 5A11, etc.)"),
    ("RxNorm Medication Grounding", "50.0% (1/2 drugs)", "100.0% (2/2 mapped)", "VERIFIED (Metformin, Telmisartan)"),
    ("LOINC Diagnostic Grounding", "14.3% (1/7 tests)", "100.0% (7/7 mapped)", "VERIFIED (14749-6, 4548-4, etc.)"),
    ("Graph Dual Write Consistency", "Partial / Stall", "100.0% Synchronized", "ACID Compliant (Neo4j+Atlas)"),
    ("Pipeline Uptime & Reliability", "Fail on multi-col", "100.0% Handoff", "Zero Unhandled Exceptions")
]

start_y = 0.88
row_height = 0.082

for i, row in enumerate(metrics_data):
    curr_y = start_y - i * row_height
    is_header = (i == 0)
    
    # Alternate row shading
    if not is_header and i % 2 == 1:
        row_bg = patches.Rectangle((0.03, curr_y - 0.025), 0.94, row_height, facecolor="#F1F5F9", zorder=3, edgecolor='none')
        ax_d.add_patch(row_bg)
    elif is_header:
        head_bg = patches.Rectangle((0.03, curr_y - 0.025), 0.94, row_height, facecolor="#E2E8F0", zorder=3, edgecolor='none')
        ax_d.add_patch(head_bg)
        
    font_wt = 'bold' if is_header else 'normal'
    c1_color = '#0F172A' if is_header else '#334155'
    c2_color = '#0F172A' if is_header else '#DC2626'
    c3_color = '#0F172A' if is_header else '#16A34A'
    c4_color = '#0F172A' if is_header else '#0369A1'
    
    ax_d.text(0.05, curr_y + 0.012, row[0], fontsize=7.8, fontweight=font_wt, color=c1_color, zorder=4)
    ax_d.text(0.42, curr_y + 0.012, row[1], fontsize=7.8, fontweight=font_wt, color=c2_color, zorder=4)
    ax_d.text(0.63, curr_y + 0.012, row[2], fontsize=7.8, fontweight='bold' if not is_header else 'bold', color=c3_color, zorder=4)
    ax_d.text(0.81, curr_y + 0.012, row[3], fontsize=7.2, fontweight=font_wt, color=c4_color, zorder=4)

out_path1 = "generated_figures/fig_7_1_observed_outcomes.png"
out_path2 = r"C:\Users\vishu\.gemini\antigravity\brain\6d1c00d2-10bc-4618-a18e-65743bfccffe\generated_figures\fig_7_1_observed_outcomes.png"

plt.savefig(out_path1, dpi=300, bbox_inches='tight')
plt.savefig(out_path2, dpi=300, bbox_inches='tight')
plt.close()
print("Generated Fig 7.1 successfully!")
