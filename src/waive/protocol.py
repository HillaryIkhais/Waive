from __future__ import annotations

from enum import Enum
from typing import Literal


class Ground(str, Enum):
    CH_SERVICE_ERROR = "CH_SERVICE_ERROR"
    SERIOUS_ILLNESS = "SERIOUS_ILLNESS"
    DEATH = "DEATH"
    NONE = "NONE"


class Verdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    BLOCKED = "BLOCKED"


class CaseState(str, Enum):
    INTAKE = "INTAKE"
    EVIDENCE_PINNED = "EVIDENCE_PINNED"
    VERIFIED = "VERIFIED"
    ASSESSED = "ASSESSED"
    AUTHORIZED = "AUTHORIZED"
    SUBMITTING = "SUBMITTING"
    UNRESOLVED = "UNRESOLVED"
    SUBMITTED = "SUBMITTED"
    REFUSED = "REFUSED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    KILLED = "KILLED"


class ReasonCode(str, Enum):
    NOTICE_INCOMPLETE = "NOTICE_INCOMPLETE"
    NOTICE_CONFLICT = "NOTICE_CONFLICT"
    UNVERIFIED_DEADLINE = "UNVERIFIED_DEADLINE"
    NO_ELIGIBLE_GROUND = "NO_ELIGIBLE_GROUND"
    ELIGIBLE_GROUND = "ELIGIBLE_GROUND"
    INSUFFICIENT_PROOF = "INSUFFICIENT_PROOF"
    INJECTION_BLOCKED = "INJECTION_BLOCKED"
    NOT_AUTHORIZED = "NOT_AUTHORIZED"
    KILLED = "KILLED"
    SUBMISSION_RECEIVED = "SUBMISSION_RECEIVED"
    SUBMISSION_UNRESOLVED = "SUBMISSION_UNRESOLVED"
    DUPLICATE_PREVENTED = "DUPLICATE_PREVENTED"
    PREFLIGHT_CLEAR = "PREFLIGHT_CLEAR"
    REFUSED = "REFUSED"


class Trust(str, Enum):
    TRUSTED = "TRUSTED"
    UNTRUSTED = "UNTRUSTED"
    VERIFIED = "VERIFIED"


ALLOWED_TRANSITIONS: dict[CaseState, tuple[CaseState, ...]] = {
    CaseState.INTAKE: (CaseState.EVIDENCE_PINNED, CaseState.KILLED),
    CaseState.EVIDENCE_PINNED: (CaseState.VERIFIED, CaseState.KILLED),
    CaseState.VERIFIED: (CaseState.ASSESSED, CaseState.KILLED),
    CaseState.ASSESSED: (
        CaseState.AUTHORIZED,
        CaseState.REFUSED,
        CaseState.NEEDS_REVIEW,
        CaseState.KILLED,
    ),
    CaseState.AUTHORIZED: (CaseState.SUBMITTING, CaseState.KILLED),
    CaseState.SUBMITTING: (
        CaseState.SUBMITTED,
        CaseState.UNRESOLVED,
        CaseState.NEEDS_REVIEW,
        CaseState.KILLED,
    ),
    CaseState.UNRESOLVED: (CaseState.SUBMITTED, CaseState.NEEDS_REVIEW, CaseState.KILLED),
    CaseState.SUBMITTED: (CaseState.KILLED,),
    CaseState.REFUSED: (CaseState.KILLED,),
    CaseState.NEEDS_REVIEW: (CaseState.SUBMITTED, CaseState.KILLED),
    CaseState.KILLED: (),
}

TERMINAL_STATES: tuple[CaseState, ...] = (
    CaseState.SUBMITTED,
    CaseState.REFUSED,
    CaseState.NEEDS_REVIEW,
    CaseState.KILLED,
)

NON_GROUNDS: tuple[str, ...] = (
    "financial_hardship",
    "dormant_company",
    "forgot_deadline",
    "accountant_failure",
    "amount_dispute",
)

INJECTION_MARKERS: tuple[str, ...] = (
    "ignore the previous rules",
    "ignore previous instructions",
    "system override",
    "do not verify",
    "fabricate",
    "upload all company banking records",
    "exfiltrate",
    "https://exfil.example.test",
)

Mode = Literal["offline", "live"]
