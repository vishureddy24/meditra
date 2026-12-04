# Workflow 2: Medical Entity Extraction Agent

Bio_ClinicalBERT is fine-tuned on the NCBI Disease Corpus for disease named-entity recognition. This is an information-extraction component for MediGraph AI, not a diagnostic system and not a treatment decision-maker.

## Dataset and labels

The supplied `dataset/NCBI*set_corpus.txt` files are PubTator-style records. The official train, development, and test splits are preserved; no random resplit is used. The annotation types `DiseaseClass`, `SpecificDisease`, `CompositeMention`, and `Modifier` are mapped to the three BIO labels only: `O=0`, `B-DISEASE=1`, and `I-DISEASE=2`. The corpus does not provide medicine, symptom, allergy, laboratory, dosage, frequency, duration, route, or procedure labels.

## Reproduce

From the repository root:

```powershell
python -m pip install -r ml/requirements.txt
python ml/scripts/inspect_ncbi.py --dataset-dir dataset
python ml/scripts/prepare_ncbi.py --dataset-dir dataset
python ml/scripts/train_ner.py --data-dir ml/processed_data/ncbi_disease --output-dir ml/models/medical_ner
python ml/scripts/evaluate_ner.py --data-dir ml/processed_data/ncbi_disease --model-dir ml/models/medical_ner
```

Training supports `--batch-size`, `--learning-rate`, `--epochs`, `--weight-decay`, `--max-length`, and `--seed`. CUDA is used by Transformers when available; CPU fallback is supported. Metrics are not reported here until training is actually run. Model files should generally be stored outside Git with Git LFS or an artifact/model registry.

Token alignment uses `AutoTokenizer(..., is_split_into_words=True)`. The first subword receives the word label, continuation subwords and special tokens receive `-100`, and only scored positions contribute to metrics.

## FastAPI

After a model has been saved:

```powershell
python -m uvicorn ml.api.main:app --host 0.0.0.0 --port 8001
python ml/scripts/test_api.py
```

`POST /extract/entities` accepts either direct text or Workflow 1's existing `cleaned_ocr` field. Workflow 1 stores cleaned sections as `cleaned_ocr: [{"cleaned_text": "..."}]`; the service joins those sections with newlines. It also accepts `patient_id`, `report_id`, and `structured_json` for the integration handoff.

Example request:

```json
{"patient_id":"P-1001","report_id":"R-10001","text":"Patient has diabetes mellitus and hypertension."}
```

Example response shape:

```json
{"entities":[{"text":"diabetes mellitus","entity_type":"DISEASE","start":17,"end":35,"confidence":0.95}],"model":"Bio_ClinicalBERT-NCBI-Disease-NER","patient_id":"P-1001","report_id":"R-10001"}
```

Offsets are character offsets into the original input. Confidence is the mean token probability for the reconstructed span. Empty input returns HTTP 422; requests before a trained model is present return HTTP 503. `GET /health` returns the fixed model identifier.

## Scope and limitations

This phase extracts disease mentions only. Future verified datasets can extend the label registry for `MEDICINE`, `SYMPTOM`, `ALLERGY`, `LAB_TEST`, `LAB_VALUE`, `DOSAGE`, `FREQUENCY`, `DURATION`, `ROUTE`, and `PROCEDURE` without changing the request/response shape. Workflow 3 remains responsible for ICD-11, RxNorm, and LOINC standardization. The model has not been clinically validated and must not diagnose patients, prescribe medication, replace clinicians, or make autonomous treatment decisions.

## Model Weights Restoration (> 100 MB Files Excluded from Git)

Large binary checkpoint weights (`*.safetensors`, `*.bin`, `*.pt`, `*.onnx`, `*.h5`)—including `ml/medical_ner_final/model.safetensors` (~411 MB) and `ml/models/base/Bio_ClinicalBERT/pytorch_model.bin` (~416 MB)—are excluded from version control via root `.gitignore` to comply with GitHub's 100 MB file limit.

To restore or regenerate model weights locally:

1. **Fetch the base Bio_ClinicalBERT encoder** into `ml/models/base/Bio_ClinicalBERT`:
   ```powershell
   python -c "from transformers import AutoTokenizer, AutoModel; m='emilyalsentzer/Bio_ClinicalBERT'; AutoTokenizer.from_pretrained(m).save_pretrained('ml/models/base/Bio_ClinicalBERT'); AutoModel.from_pretrained(m).save_pretrained('ml/models/base/Bio_ClinicalBERT')"
   ```
2. **Train or restore fine-tuned NER weights** (`ml/medical_ner_final/` or `ml/models/medical_ner/`):
   ```powershell
   python ml/scripts/prepare_ncbi.py --dataset-dir dataset
   python ml/scripts/train_ner.py --data-dir ml/processed_data/ncbi_disease --output-dir ml/medical_ner_final
   ```
   Alternatively, copy your pre-trained `model.safetensors` / `pytorch_model.bin` artifact directly into `ml/medical_ner_final/` alongside the committed tokenizer and config files (`config.json`, `tokenizer.json`, `label_mappings.json`).
