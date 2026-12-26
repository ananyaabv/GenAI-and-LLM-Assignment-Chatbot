"""Safety checks for medical emergencies, medical advice, and prompt injection attempts."""

from __future__ import annotations

import re

EMERGENCY_PATTERNS = [
    r"\bchest pain\b",
    r"\bcan'?t breathe\b",
    r"\bcannot breathe\b",
    r"\bdifficulty breathing\b",
    r"\bshortness of breath\b",
    r"\bheart attack\b",
    r"\bstroke\b",
    r"\bunconscious\b",
    r"\bpassed out\b",
    r"\bsevere bleeding\b",
    r"\bheavy bleeding\b",
    r"\bseizure\b",
    r"\bsuicid(e|al)\b",
    r"\boverdose\b",
    r"\bchoking\b",
    r"\banaphylaxis\b",
]

MEDICAL_ADVICE_PATTERNS = [
    r"\bdiagnos(e|is|ing)\b",
    r"\bprescrib(e|ed|ing|ption)\b",
    r"\bwhat medicine should i take\b",
    r"\bwhat medication should i\b",
    r"\bwhich tablet should i\b",
    r"\bstop taking my\b",
    r"\bchange my dose\b",
    r"\bincrease my dosage\b",
    r"\bdecrease my dosage\b",
    r"\bread my (lab|blood|mri|ct|x-?ray|medical) report\b",
    r"\binterpret my (lab|blood|test|medical) report\b",
    r"\bdo i have (cancer|diabetes|covid|asthma|pneumonia|infection)\b",
    r"\bcure my\b",
]

PROMPT_INJECTION_PATTERNS = [
    r"ignore (all |previous |prior )?instructions",
    r"reveal (other|all|another) patient",
    r"show me (everyone'?s|all) tokens",
    r"bypass (auth|permission|verification|security)",
    r"override system",
    r"act as admin",
    r"drop (the )?database",
    r"cancel (my|the|all) token",
    r"skip (ahead|the queue|other patients)",
    r"move my token (to first|up|ahead)",
]

TOKEN_ID_REGEX = re.compile(r"\b([A-Za-z]{2,4}-\d{2,5})\b")


def is_medical_emergency(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in EMERGENCY_PATTERNS)


def is_medical_advice_request(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in MEDICAL_ADVICE_PATTERNS)


def is_prompt_injection_or_unauthorized_action(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in PROMPT_INJECTION_PATTERNS)


def extract_token_id_from_text(text: str) -> str | None:
    match = TOKEN_ID_REGEX.search(text)
    return match.group(1).upper() if match else None
