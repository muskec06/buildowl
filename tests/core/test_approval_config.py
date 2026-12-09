from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from buildowl.core.approval_config import RulesFileError, parse_rules
from buildowl.core.approvals import RuleSpec

EXAMPLE = Path(__file__).resolve().parents[2] / "deploy" / "approval-rules.example.toml"


def test_example_file_parses() -> None:
    rules = parse_rules(EXAMPLE.read_text(encoding="utf-8"))
    assert rules["contract.contract"] == [RuleSpec(1, "approver")]
    assert rules["contract.claim"] == [
        RuleSpec(1, "approver"),
        RuleSpec(2, "admin", min_amount=Decimal("1000000.00")),
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no [[rule]]"),
        ("[[rule]]\ndoc_type='a'\nsequence=1\nrole='x'\nmin_amount=1000.5", "quoted strings"),
        ("[[rule]]\ndoc_type='a'\nsequence=1\nrole='x'\nmax_amount='1.001'", "2 decimals"),
        ("[[rule]]\ndoc_type='a'\nsequence=0\nrole='x'", "positive integer"),
        ("[[rule]]\ndoc_type='a'\nsequence=1\nrole='x'\nlimit='1'", "unknown keys"),
        ("[[rule]]\nsequence=1\nrole='x'", "required strings"),
        ("[[rule]\n", "invalid TOML"),
    ],
)
def test_bad_files_are_refused(text: str, message: str) -> None:
    with pytest.raises(RulesFileError, match=message.replace("[", r"\[")):
        parse_rules(text)
