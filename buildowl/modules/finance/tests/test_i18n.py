import json
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
WEB_I18N = PACKAGE.parents[2] / "apps" / "web" / "src" / "i18n"


def test_server_texts_match_the_web_catalog() -> None:
    for locale in ("tr", "en"):
        web = json.loads((WEB_I18N / f"{locale}.json").read_text(encoding="utf-8"))
        server = json.loads((PACKAGE / "i18n" / f"{locale}.json").read_text(encoding="utf-8"))
        assert {k: web[k] for k in server} == server
