import sys
sys.path.insert(0, r"c:\Users\vishu\Downloads\mediTra\backend")

from app.services.disease_ner_service import load_ner_model, get_device
import torch
import torch.nn.functional as F

print("Loading model...")
tokenizer, model = load_ner_model()
print(f"Model id2label: {model.config.id2label}")

texts = [
    "Patient has diabetes.",
    "Patient has diabetes mellitus and hypertension.",
    "Patient was diagnosed with chronic kidney disease.",
    "History of type 2 diabetes."
]

for text in texts:
    print(f"\n--- TEXT: '{text}' ---")
    inputs = tokenizer(text, return_tensors="pt")
    with torch.no_grad():
        out = model(**inputs)
        probs = F.softmax(out.logits[0], dim=-1)
        preds = torch.argmax(probs, dim=-1)
        tokens = tokenizer.convert_ids_to_tokens(inputs["input_ids"][0])
        offsets = tokenizer(text, return_offsets_mapping=True)["offset_mapping"]
        
        for tok, pred, prob, off in zip(tokens, preds, probs, offsets):
            label = model.config.id2label[pred.item()]
            prob_list = [round(p, 4) for p in prob.tolist()]
            print(f"Token: {tok:15s} | Offset: {str(off):10s} | Label: {label:10s} | Probs: {prob_list}")
