import sys
sys.path.insert(0, 'backend')
import json
import urllib.request
import urllib.parse
from app.services.rxnorm_service import search_rxnorm_medicine

for q in ["Metformin 500 MG", "Amoxicillin", "Aspirin", "xyznonexistentdrug999"]:
    res = search_rxnorm_medicine(q)
    print(q, "->", res)
