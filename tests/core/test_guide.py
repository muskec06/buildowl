from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Bold in the guide but not a name on a screen.
PLAIN = {"Proje seçimi", "Listeler", "Belgenin yolu", "aynı gider türüne"}


def test_the_guide_uses_the_names_on_the_screens() -> None:
    texts = json.loads((ROOT / "apps/web/src/i18n/tr.json").read_text(encoding="utf-8"))
    guide = (ROOT / "docs/KILAVUZ.md").read_text(encoding="utf-8").split("## Sık sorulanlar")[0]
    names = {re.sub(r"\s+", " ", n).rstrip(":") for n in re.findall(r"\*\*(.+?)\*\*", guide, re.S)}
    assert len(names) > 40
    assert sorted(names - PLAIN - set(texts.values())) == []
