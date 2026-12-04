import re


def clean_text(raw_text: str) -> str:
    text = raw_text.replace("\r", "\n")
    text = re.sub(r"[\u00A0\u2000-\u200F]+", " ", text)
    text = re.sub(r"[^\S\r\n]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    text = re.sub(r"(\bPage\b\s*\d+)|(\b\d+\s*of\s*\d+\b)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"(^|\n)\s*[A-Za-z ]{2,30}\s*\n(?=.*\n.*\n)", "\n", text)
    text = re.sub(r"[^\w\s\-\.,:%/()]+", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"([a-z])\-\n([a-z])", r"\1\2", text)
    text = re.sub(r"\n\s*\n", "\n", text)
    return text.strip()
