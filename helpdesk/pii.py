"""PII redaction. Pure regex so it is deterministic, fast and testable without a model."""

import re

# Shared mailboxes are published in the policies, so employees must be able to see them.
PUBLIC_EMAILS = {"hr@acme.example", "it-helpdesk@acme.example", "payroll@acme.example"}


def _luhn_ok(number: str) -> bool:
    digits = [int(d) for d in number if d.isdigit()][::-1]
    total = sum(digits[0::2]) + sum(sum(divmod(2 * d, 10)) for d in digits[1::2])
    return total % 10 == 0


# Order matters: specific formats run before the generic long-number rule.
_RULES: list[tuple[str, re.Pattern, object]] = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), lambda m: m.lower() not in PUBLIC_EMAILS),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I), None),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), None),
    ("CARD", re.compile(r"\b(?=[2346]|5[1-5])\d(?:[ -]?\d){12,18}\b"), _luhn_ok),
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b"), None),
    ("PHONE", re.compile(r"(?<![\w+])(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}\b"), None),
    ("PHONE", re.compile(r"(?<![\w+])\+\d{1,3}(?:[ -]?\(?\d{2,5}\)?){2,4}\b"), None),
    ("ACCOUNT", re.compile(r"\b\d{9,18}\b"), None),
]
# Models like typographic hyphens and non-breaking spaces, which would slip past the rules.
_ODD_CHARS = str.maketrans({c: "-" for c in "\u2010\u2011\u2012\u2013"} | {c: " " for c in "\u00a0\u202f\u2009"})


def redact(text: str) -> tuple[str, list[str]]:
    """Return the text with PII replaced, plus the kinds of PII that were found."""
    text = text.translate(_ODD_CHARS)
    found: list[str] = []
    for kind, pattern, check in _RULES:

        def replace(match: re.Match) -> str:
            if check and not check(match.group()):
                return match.group()
            if kind not in found:
                found.append(kind)
            return f"[REDACTED {kind}]"

        text = pattern.sub(replace, text)
    return text, found
