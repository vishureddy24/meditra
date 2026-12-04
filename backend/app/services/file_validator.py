import re
import secrets
from typing import Tuple


def sanitize_filename(filename: str) -> str:
    """
    Sanitizes filenames to prevent path traversal and shell injection vulnerabilities.
    """
    # Keep only alphanumeric, periods, dashes, and underscores
    sanitized = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
    # Remove leading dots or underscores
    sanitized = sanitized.lstrip("._")
    return sanitized or "unnamed_report"


def validate_file_header(file_bytes: bytes, filename: str) -> Tuple[bool, str]:
    """
    Validates file signatures (magic bytes) to ensure they match allowed formats.
    Allowed: PDF, PNG, JPEG.
    Renamed executables (e.g. starting with MZ 'b"MZ"') or scripts are rejected.
    """
    if len(file_bytes) < 4:
        return False, "File is too small to inspect."

    ext = filename.split(".")[-1].lower() if "." in filename else ""

    # Check actual file signature bytes
    is_pdf = file_bytes.startswith(b"%PDF")
    is_png = file_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    is_jpg = file_bytes.startswith(b"\xff\xd8\xff")

    # Guard against renamed executable payloads (DOS/Windows PE starts with b'MZ')
    if file_bytes.startswith(b"MZ") or file_bytes.startswith(b"#!"):
        return False, "Executable or script binary headers are strictly blocked."

    if ext == "pdf":
        if not is_pdf:
            return False, "File signature does not match PDF format (spoofed extension)."
    elif ext in ["png", "jpg", "jpeg"]:
        if not (is_png or is_jpg):
            return False, "File signature does not match PNG/JPEG formats (spoofed extension)."
    else:
        return False, "Unsupported file extension. Only PDF, PNG, and JPEG are allowed."

    return True, "File signature verified successfully."


def run_antivirus_scan(file_bytes: bytes) -> Tuple[bool, str]:
    """
    Mock antivirus/sandbox scanner.
    Triggers rejection on standard EICAR test string or simulated malware headers.
    """
    # EICAR standard anti-virus test string
    eicar_signature = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    if eicar_signature in file_bytes or b"MALWARE_TEST_TRIGGER" in file_bytes:
        return False, "Threat detected by malware scanner (quarantined)."
    return True, "clean"


def get_private_storage_path() -> str:
    """
    Generates a randomized object key to prevent direct enumeration of files.
    """
    random_id = secrets.token_hex(16)
    return f"reports/{random_id}/original_file"
