"""Every API endpoint against callers who must not see or touch a record.

Two organizations hold the same kinds of records, made through the API. The endpoints come from
OpenAPI, so a new one is swept too: `test_sweep_is_complete` fails until its records are known.
"""

from __future__ import annotations

import copy
import io
import re
import uuid
import zipfile
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient, Response
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.db import Base
from buildowl.core.models import CostCode, Project
from buildowl.core.modules import load_modules
from buildowl.core.permissions import load_context
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from buildowl.modules.supplier.service import DEFAULT_CRITERIA
from tests.db.fixtures import login

pytestmark = pytest.mark.db
V1 = "/api/v1"
AMOUNT = "7654321.09"  # every amount of the records holds these digits
LATER = str(date.today() + timedelta(days=9))
TOMORROW = str(date.today() + timedelta(days=1))
MONEY = re.compile(r"\d{4,}\.\d")  # amounts and what is calculated from them
REFUSED = (403, 404)


@dataclass
class World:
    """One organization: record ids by name, and the bodies that made them."""

    name: str
    api: AsyncClient
    session: AsyncSession
    ids: dict[str, str] = field(default_factory=dict[str, str])
    ctx: Any = None

    @property
    def admin(self) -> str:
        return f"{self.name}-admin@example.invalid"

    def fill(self, value: Any) -> Any:
        """Replace "$name" by the record's id."""
        if isinstance(value, dict):
            return {k: self.fill(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.fill(v) for v in value]
        if isinstance(value, str) and value.startswith("$"):
            return self.ids[value[1:]]
        return value

    async def approve(self, doc_type: str, name: str) -> None:
        doc = await documents.get_document(
            self.session, self.ctx, doc_type, uuid.UUID(self.ids[name])
        )
        self.ids[f"{name}_doc"] = str(doc.id)
        await documents.import_approved(self.session, self.ctx, doc, "test")


@dataclass(frozen=True)
class Step:
    """A request that makes a record; `save` maps id names to paths in the answer."""

    method: str
    path: str
    body: dict[str, Any]
    save: dict[str, str]
    approve: str | None = None
    file: bool = False


def jpeg(seed_: str) -> bytes:
    out = io.BytesIO()
    color = (len(seed_) * 7 % 255, sum(seed_.encode()) % 255, 90)
    Image.new("RGB", (64, 48), color).save(out, format="JPEG")
    return out.getvalue()


LINE = {"description": "Örnek malzeme", "quantity": "1", "unit": "ad", "cost_code_id": "$code",
        "work_item_id": "$work_item"}  # fmt: skip
SCORES = dict.fromkeys(DEFAULT_CRITERIA, 4)
STEPS = (
    Step("post", "/parties", {"name": "Örnek Firma", "tax_no": "1234567890"}, {"party": "id"}),
    Step("post", "/projects/{project_id}/locations", {"code": "B1", "name": "Örnek Blok"},
         {"location_root": "id"}),
    Step("post", "/projects/{project_id}/locations",
         {"code": "B2", "name": "Örnek Kat", "parent_id": "$location_root"}, {"location": "id"}),
    Step("post", "/projects/{project_id}/work-items", {"code": "1", "name": "Örnek kalıp"},
         {"work_item_root": "id"}),
    Step("post", "/projects/{project_id}/work-items",
         {"code": "1.1", "name": "Örnek kat kalıbı", "parent_id": "$work_item_root",
          "cost_code_id": "$code", "location_id": "$location"}, {"work_item": "id"}),
    Step("post", "/contract/contracts",
         {"project_id": "$project", "party_id": "$party", "unit_id": "$code", "number": "K-1",
          "amount": AMOUNT}, {"contract": "id"}, "contract.contract"),
    Step("post", "/contract/contracts",
         {"project_id": "$project", "party_id": "$party", "number": "K-2", "amount": AMOUNT},
         {"contract_done": "id"}, "contract.contract"),
    Step("post", "/contract/contracts/{contract_id}/extra-works",
         {"order_date": "2026-12-01", "amount": AMOUNT, "description": "Örnek ek iş"},
         {"extra": "extra_works.0.id"}),
    Step("post", "/contract/contracts/{contract_id}/claims",
         {"period_end": "2026-11-30", "gross": AMOUNT}, {"claim": "claim.id"}, "contract.claim"),
    Step("post", "/contract/contracts/{contract_id}/retention-releases",
         {"release_date": "2026-12-02", "amount": "1.09"}, {"release": "releases.0.id"},
         "contract.retention_release"),
    Step("post", "/procurement/requests",
         {"project_id": "$project", "request_date": "2026-12-01", "lines": [LINE]},
         {"request": "request.id", "request_line": "lines.0.id"}, "procurement.request"),
    Step("post", "/procurement/quotes",
         {"request_id": "$request", "party_id": "$party", "quote_date": "2026-12-02",
          "lines": [{"request_line_id": "$request_line", "unit_price": AMOUNT}]},
         {"quote": "quote.id"}),
    Step("post", "/procurement/orders", {"quote_id": "$quote", "order_date": "2026-12-03"},
         {"order_quoted": "order.id"}),
    Step("post", "/procurement/orders",
         {"project_id": "$project", "party_id": "$party", "order_date": "2026-12-03",
          "lines": [{**LINE, "unit_price": AMOUNT}]},
         {"order": "order.id", "order_line": "lines.0.id"}, "procurement.order"),
    Step("post", "/procurement/deliveries",
         {"order_id": "$order", "delivered_on": "2026-12-04",
          "lines": [{"order_line_id": "$order_line", "quantity": "1"}]}, {"delivery": "id"}),
    Step("post", "/cost/budgets",
         {"project_id": "$project", "lines": [{"cost_code_id": "$code", "amount": AMOUNT}]},
         {"budget": "budget.id"}, "cost.budget"),
    Step("post", "/cost/expenses",
         {"project_id": "$project", "cost_code_id": "$code", "party_id": "$party", "net": AMOUNT,
          "expense_date": "2026-12-05", "description": "Örnek gider", "vat_rate": "0.20"},
         {"expense": "expense.id"}, "cost.expense"),
    Step("post", "/finance/payments",
         {"project_id": "$project", "party_id": "$party", "payment_date": "2026-12-06",
          "amount": AMOUNT, "method": "cheque",
          "allocations": [{"kind": "expense", "target_id": "$expense", "amount": AMOUNT}]},
         {"payment": "payment.id"}, "finance.payment"),
    Step("post", "/finance/cheques",
         {"project_id": "$project", "party_id": "$party", "payment_id": "$payment",
          "direction": "issued", "bank": "Örnek Banka", "cheque_no": "1", "drawer": "Örnek",
          "due_date": "2026-12-30", "amount": AMOUNT}, {"cheque": "cheque.id"}),
    Step("put", "/schedule/plan", {"project_id": "$project", "start_date": "2026-12-01"}, {}),
    Step("post", "/schedule/activities",
         {"project_id": "$project", "code": "A1", "name": "Örnek kazı", "duration": 5,
          "work_item_id": "$work_item"}, {"activity": "id"}),
    Step("post", "/schedule/activities",
         {"project_id": "$project", "code": "A2", "name": "Örnek beton", "duration": 5},
         {"activity_next": "id"}),
    Step("post", "/schedule/dependencies",
         {"predecessor_id": "$activity", "successor_id": "$activity_next"}, {"dependency": "id"}),
    Step("post", "/site/photos",
         {"project_id": "$project", "location_id": "$location", "work_item_id": "$work_item",
          "cost_code_id": "$code"}, {"photo": "id"}, file=True),
    Step("post", "/site/punch",
         {"project_id": "$project", "title": "Örnek eksik", "location_id": "$location",
          "work_item_id": "$work_item", "party_id": "$party", "photo_ids": ["$photo"]},
         {"punch": "item.id"}),
    Step("post", "/site/reports",
         {"project_id": "$project", "report_date": "2026-12-07",
          "crew": [{"trade": "Örnek ekip", "headcount": 3, "party_id": "$party"}],
          "progress": [{"work_item_id": "$work_item", "percent": "10"}]},
         {"report": "report.id"}),
    Step("post", "/supplier/suppliers/{party_id}/contacts", {"name": "Örnek Kişi"},
         {"contact": "id"}),
    Step("post", "/supplier/suppliers/{party_id}/documents", {"kind": "insurance"},
         {"supplier_document": "id"}),
    Step("post", "/supplier/suppliers/{party_id}/evaluations",
         {"project_id": "$project", "evaluated_on": "2026-12-08", "scores": SCORES,
          "document_id": "$contract_doc"}, {"evaluation": "items.0.id"}),
    Step("post", "/documents/{document_id}/comments", {"body": "Örnek yorum"}, {}),
    Step("post", "/files", {"document_id": "$contract_doc"}, {"attachment": "id"}, file=True),
    Step("put", "/views", {"list_key": "contract.contracts", "name": "Örnek", "state": {}},
         {"view": "id"}),
    Step("post", "/cost-codes", {"code": "ORN", "name": "Örnek tür", "parent_id": "$code"},
         {"cost_code": "id"}),
    Step("post", "/admin/users",
         {"email": "$user_email", "display_name": "Örnek Kişi", "password": "uzun-ve-guclu-parola",
          "project_roles": [{"project_id": "$project", "role": "site"}]}, {"user": "id"}),
    Step("post", "/approvals/delegations",
         {"delegate_id": "$user", "starts_on": TOMORROW, "ends_on": TOMORROW},
         {"delegation": "id"}),
)  # fmt: skip

# The record behind each path parameter; the longest matching prefix wins.
PATH_IDS = {
    ("/supplier/documents", "document_id"): "supplier_document",
    ("/work-items", "item_id"): "work_item",
    ("/site/punch", "item_id"): "punch",
    ("/contract/closeout-records", "entity_id"): "extra",
    ("", "account_id"): "final",
    ("", "activity_id"): "activity",
    ("", "attachment_id"): "attachment",
    ("", "budget_id"): "budget",
    ("", "cheque_id"): "cheque",
    ("", "claim_id"): "claim",
    ("", "contact_id"): "contact",
    ("", "contract_id"): "contract",
    ("", "delegation_id"): "delegation",
    ("", "dependency_id"): "dependency",
    ("", "cost_code_id"): "cost_code",
    ("", "document_id"): "contract_doc",
    ("", "evaluation_id"): "evaluation",
    ("", "expense_id"): "expense",
    ("", "extra_id"): "extra",
    ("", "location_id"): "location",
    ("", "order_id"): "order",
    ("", "party_id"): "party",
    ("", "payment_id"): "payment",
    ("", "photo_id"): "photo",
    ("", "project_id"): "project",
    ("", "quote_id"): "quote",
    ("", "release_id"): "release",
    ("", "report_id"): "report",
    ("", "request_id"): "request",
    ("", "user_id"): "user",
    ("", "view_id"): "view",
}
QUERY_IDS = {"cost_code_id": "code", "unit_id": "code", "entity_id": "photo",
             "work_item_id": "work_item"}  # fmt: skip
# Valid bodies for writes on an existing record, where the schema has required fields.
BODIES: dict[str, dict[str, Any]] = {
    "/admin/users/{user_id}/password": {"password": "uzun-ve-guclu-parola"},
    "/contract/claims/{claim_id}/correct": {"reason": "x", "changes": {"note": "x"}},
    "/contract/contracts/{contract_id}/correct": {"reason": "x", "changes": {"number": "x"}},
    "/contract/contracts/{contract_id}/claims/preview": {"period_end": "2026-12-31", "gross": "1"},
    "/contract/contracts/{contract_id}/final-account": {"account_date": "2026-12-31"},
    "/documents/{document_id}/cancel": {"reason": "x"},
    "/documents/{document_id}/return": {"reason": "x"},
    "/finance/cheques/{cheque_id}/status": {"status": "paid"},
    "/site/punch/{item_id}/photos": {"photo_ids": ["$photo"]},
    "/site/punch/{item_id}/transition": {"to": "resolved"},
    "/supplier/contacts/{contact_id}": {"name": "x"},
    "/supplier/documents/{document_id}": {"kind": "other"},
}
# Fields that point at a record: (method, path, body); "$name" is another caller's record.
# Creating bodies are swept field by field from STEPS; these are the changes and rarer fields.
REFERENCES: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("post", "/approvals/delegations", {"user_id": "$admin_user", "delegate_id": "@user",
                                        "starts_on": LATER, "ends_on": LATER}),
    ("patch", "/admin/users/{user_id}", {"project_roles": [{"project_id": "$project",
                                                            "role": "site"}]}),
    ("put", "/admin/settings", {"key": "rate.vat", "value": "0.1", "project_id": "$project"}),
    ("patch", "/cost-codes/{cost_code_id}", {"parent_id": "$code"}),
    ("patch", "/contract/contracts/{contract_id}", {"party_id": "$party"}),
    ("patch", "/contract/contracts/{contract_id}", {"unit_id": "$code"}),
    ("post", "/contract/contracts/{contract_id}/correct",
     {"reason": "x", "changes": {"party_id": "$party"}}),
    ("post", "/cost/budgets", {"project_id": "@project", "revision_of": "$budget",
                               "lines": [{"cost_code_id": "@code", "amount": "1"}]}),
    ("post", "/files", {"entity": "site.photo", "entity_id": "$photo"}),
    ("post", "/files", {"project_id": "$project"}),
    ("patch", "/cost/budgets/{budget_id}", {"lines": [{"cost_code_id": "$code", "amount": "1"}]}),
    ("patch", "/cost/expenses/{expense_id}", {"cost_code_id": "$code"}),
    ("patch", "/cost/expenses/{expense_id}", {"party_id": "$party"}),
    ("post", "/finance/cheques/{cheque_id}/status", {"status": "endorsed", "party_id": "$party"}),
    (
        "post",
        "/finance/cheques/{cheque_id}/status",
        {"status": "endorsed", "party_id": "@party", "payment_id": "$payment"},
    ),
    ("patch", "/finance/payments/{payment_id}", {"party_id": "$party"}),
    *(("patch", "/finance/payments/{payment_id}",
       {"allocations": [{"kind": kind, "target_id": target, "amount": "1"}]})
      for kind, target in (("claim", "$claim"), ("advance", "$contract"), ("retention", "$release"),
                           ("purchase_order", "$order"), ("expense", "$expense"))),
    ("patch", "/locations/{location_id}", {"parent_id": "$location_root"}),
    ("patch", "/procurement/orders/{order_id}",
     {"lines": [{**LINE, "cost_code_id": "$code", "work_item_id": None, "unit_price": "1"}]}),
    ("patch", "/procurement/orders/{order_id}",
     {"lines": [{**LINE, "cost_code_id": "@code", "unit_price": "1"}]}),
    ("patch", "/procurement/orders/{order_id}",
     {"quantities": [{"id": "$order_line", "quantity": "1"}]}),
    ("patch", "/procurement/quotes/{quote_id}", {"party_id": "$party"}),
    ("patch", "/procurement/quotes/{quote_id}",
     {"lines": [{"request_line_id": "$request_line", "unit_price": "1"}]}),
    ("patch", "/procurement/requests/{request_id}",
     {"lines": [{**LINE, "cost_code_id": "@code"}]}),
    ("patch", "/schedule/activities/{activity_id}", {"work_item_id": "$work_item"}),
    ("patch", "/site/photos/{photo_id}", {"location_id": "$location"}),
    ("patch", "/site/photos/{photo_id}", {"work_item_id": "$work_item"}),
    ("patch", "/site/photos/{photo_id}", {"cost_code_id": "$code"}),
    ("patch", "/site/punch/{item_id}", {"location_id": "$location"}),
    ("patch", "/site/punch/{item_id}", {"party_id": "$party"}),
    ("patch", "/site/punch/{item_id}", {"work_item_id": "$work_item"}),
    ("post", "/site/punch/{item_id}/photos", {"photo_ids": ["$photo"]}),
    ("post", "/site/punch/{item_id}/transition", {"to": "resolved", "photo_ids": ["$photo"]}),
    ("patch", "/site/reports/{report_id}",
     {"crew": [{"trade": "x", "headcount": 1, "party_id": "$party"}]}),
    ("patch", "/site/reports/{report_id}",
     {"progress": [{"work_item_id": "$work_item", "percent": "20"}]}),
    ("patch", "/work-items/{item_id}", {"parent_id": "$work_item_root"}),
    ("patch", "/work-items/{item_id}", {"cost_code_id": "$code"}),
    ("patch", "/work-items/{item_id}", {"location_id": "$location"}),
)  # fmt: skip


def path_id(path: str, param: str) -> str:
    hits = [p for (p, name) in PATH_IDS if name == param and path.startswith(p)]
    return PATH_IDS[max(hits, key=len), param]


def url(path: str, w: World) -> str:
    return V1 + re.sub(r"\{(\w+)\}", lambda m: w.ids[path_id(path, m[1])], path)


def endpoints(api: AsyncClient) -> Iterator[tuple[str, str, dict[str, Any]]]:
    app: Any = api._transport.app  # type: ignore[attr-defined]
    for path, methods in app.openapi()["paths"].items():
        if path == f"{V1}/health":
            continue  # no organization data; it asks the configured database, not the test's
        for method, operation in methods.items():
            yield method, path.removeprefix(V1), operation


async def send(
    api: AsyncClient, method: str, target: str, body: dict[str, Any], file: bytes | None = None
) -> Response:
    if file is not None:
        form = {k: str(v) for k, v in body.items()}
        return await api.post(target, data=form, files={"file": ("a.jpg", file, "image/jpeg")})
    if method in ("get", "delete"):
        return await api.request(method.upper(), target)
    return await api.request(method.upper(), target, json=body)


def dig(value: Any, path: str) -> str:
    for key in path.split("."):
        value = value[int(key)] if key.isdigit() else value[key]
    return str(value)


async def run_step(w: World, step: Step) -> None:
    data = jpeg(w.name) if step.file else None
    r = await send(w.api, step.method, url(step.path, w), w.fill(step.body), data)
    assert r.status_code in (200, 201), (step.path, r.status_code, r.text)
    for name, where in step.save.items():
        w.ids[name] = dig(r.json(), where)
    if step.approve:
        await w.approve(step.approve, next(iter(step.save)))


async def new_world(api: AsyncClient, session: AsyncSession, name: str) -> World:
    load_modules()
    made = await seed(session, org_slug=name, org_name=f"Örnek {name}")
    w = World(name, api, session)
    user = await create_user(session, made.org.id, email=w.admin, display_name=f"Örnek {name}",
                             password="uzun-ve-guclu-parola", org_roles=("admin",))  # fmt: skip
    code = await session.scalar(select(CostCode.id).where(CostCode.org_id == made.org.id).limit(1))
    w.ctx = await load_context(session, user)
    w.ids |= {
        "project": str(made.project.id),
        "code": str(code),
        "org": str(made.org.id),
        "admin_user": str(user.id),
        "user_email": f"{name}-yeni@example.invalid",
    }  # unique on the server
    return w


async def finish(w: World) -> None:
    """The final account comes last: it closes its contract."""
    r = await w.api.post(f"{V1}/contract/contracts/{w.ids['contract_done']}/final-account",
                         json={"account_date": "2026-12-20"})  # fmt: skip
    assert r.status_code == 201, r.text
    w.ids["final"] = dig(r.json(), "final_account.id")


async def build_all(w: World) -> None:
    await login(w.api, w.admin)
    for step in STEPS:
        await run_step(w, step)
    await finish(w)


@pytest.fixture
async def owner(api: AsyncClient, session: AsyncSession) -> World:
    w = await new_world(api, session, "sahip")
    await build_all(w)
    return w


@pytest.fixture
async def stranger(owner: World) -> AsyncIterator[World]:
    """Another organization's admin, logged in, with the same kinds of records."""
    w = await new_world(owner.api, owner.session, "yabanci")
    await build_all(w)
    yield w


async def state(session: AsyncSession, w: World) -> dict[str, str]:
    """A fingerprint per table of everything the organization owns."""
    await session.flush()
    out: dict[str, str] = {}
    for table in Base.metadata.sorted_tables:
        if "org_id" in table.columns:
            out[table.name] = str(await session.scalar(
                text(f"SELECT md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) "
                     f"FROM {table.name} t WHERE org_id = :o"), {"o": w.ids["org"]}))  # fmt: skip
    return out


def readable(r: Response) -> str:
    """The answer as text; a workbook's cells and strings."""
    if r.content[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            return "\n".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
    return r.text


def leaks(r: Response, w: World, sent: str, skip: tuple[str, ...] = ()) -> list[str]:
    body = readable(r)
    return [n for n, i in w.ids.items() if n not in skip and i in body and i not in sent]


async def refused_everywhere(
    owner: World, shared: tuple[str, ...] = (), also: tuple[int, ...] = ()
) -> list[str]:
    """Call every endpoint of the owner's records as the logged-in caller; what got through."""
    problems: list[str] = []
    creates = {(s.method, s.path): s for s in STEPS}
    for method, path, _ in endpoints(owner.api):
        names = [path_id(path, p) for p in re.findall(r"\{(\w+)\}", path)]
        if not names or any(n in shared for n in names):
            continue
        step = creates.get((method, path))
        body = owner.fill(step.body if step else BODIES.get(path, {}))
        r = await send(owner.api, method, url(path, owner), body)
        if r.status_code not in REFUSED + also:
            problems.append(f"{method} {path}: {r.status_code} {r.text[:120]}")
    return problems


async def test_sweep_is_complete(api: AsyncClient) -> None:
    """A new path parameter or a new reference field must be added to the tables above."""
    app: Any = api._transport.app  # type: ignore[attr-defined]
    schemas = app.openapi()["components"]["schemas"]
    swept = str([s.body for s in STEPS]) + str(REFERENCES) + str(BODIES)
    unknown: set[str] = set()

    def walk(schema: dict[str, Any], where: str, seen: frozenset[str]) -> None:
        if "$ref" in schema:
            name = schema["$ref"].rsplit("/", 1)[-1]
            if name not in seen:
                for key, sub in schemas[name].get("properties", {}).items():
                    if '"uuid"' in str(sub).replace("'", '"') and f"'{key}'" not in swept:
                        unknown.add(f"{where}: {key}")
                    walk(sub, where, seen | {name})
        for part in [*schema.get("anyOf", []), *filter(None, [schema.get("items")])]:
            walk(part, where, seen)

    for method, path, operation in endpoints(api):
        for param in re.findall(r"\{(\w+)\}", path):
            path_id(path, param)  # KeyError / ValueError: unknown parameter
        if path.startswith(("/assistant", "/notifications")):
            continue  # own notifications and the assistant have tests of their own
        for content in operation.get("requestBody", {}).get("content", {}).values():
            walk(content["schema"], f"{method} {path}", frozenset())
    assert not unknown


async def test_another_organization_is_refused(owner: World, stranger: World) -> None:
    before = await state(owner.session, owner)
    assert await refused_everywhere(owner) == []
    assert await state(owner.session, owner) == before


async def test_foreign_ids_in_queries_show_nothing(owner: World, stranger: World) -> None:
    problems: list[str] = []
    for method, path, operation in endpoints(owner.api):
        if method != "get" or path.startswith("/auth/oidc"):
            continue
        query = [q for q in operation.get("parameters", []) if q["in"] == "query"]
        dates = {"before": "2027-01-01", "list_key": "contract.contracts", "entity": "site.photo"}
        own: dict[str, str] = {}
        for q in query:
            if q["name"] in dates and (q["required"] or q["name"] == "entity"):
                own[q["name"]] = dates[q["name"]]
            elif q["required"]:
                own[q["name"]] = stranger.ids[QUERY_IDS.get(q["name"]) or path_id("", q["name"])]
        own.pop("entity", None)
        for q in [None, *query]:
            params = dict(own)
            if q is not None:
                if '"uuid"' not in str(q["schema"]).replace("'", '"') or q["name"] == "uploaded_by":
                    continue
                params[q["name"]] = owner.ids[QUERY_IDS.get(q["name"]) or path_id("", q["name"])]
                if q["name"] == "entity_id":
                    params["entity"] = "site.photo"
            r = await owner.api.get(url(path, stranger), params=params)
            found = leaks(r, owner, str(params))
            if found or r.status_code >= 500:
                problems.append(f"{path} {q and q['name']}: {r.status_code} {found}")
    assert not problems, "\n".join(problems)


def swaps(body: Any, w: World) -> Iterator[tuple[str, Any]]:
    """Each copy of `body` with one "$name" replaced by that world's id."""

    def spots(value: Any, at: tuple[Any, ...]) -> Iterator[tuple[Any, ...]]:
        if isinstance(value, dict | list):
            pairs = value.items() if isinstance(value, dict) else enumerate(value)
            for key, sub in pairs:
                yield from spots(sub, (*at, key))
        elif isinstance(value, str) and value.startswith("$"):
            yield at

    for at in spots(body, ()):
        changed = copy.deepcopy(body)
        target = changed
        for key in at[:-1]:
            target = target[key]
        target[at[-1]] = w.ids[target[at[-1]][1:]]
        yield ".".join(map(str, at)), changed


async def test_new_records_cannot_point_at_another_organization(
    owner: World, session: AsyncSession
) -> None:
    w = await new_world(owner.api, session, "yabanci")
    await login(w.api, w.admin)
    before = await state(session, owner)
    problems: list[str] = []
    for step in STEPS:
        for where, body in swaps(step.body, owner):
            data = jpeg("swap" + where) if step.file else None
            r = await send(w.api, step.method, url(step.path, w), w.fill(body), data)
            if r.status_code < 400:
                problems.append(f"{step.method} {step.path} {where}: {r.status_code}")
        await run_step(w, step)  # the same body with own records is accepted
    assert not problems, "\n".join(problems)
    assert await state(session, owner) == before


def mixed(value: Any, owner: World, own: World) -> Any:
    """ "$name" becomes the owner's record, "@name" the caller's own."""
    if isinstance(value, dict):
        return {k: mixed(v, owner, own) for k, v in value.items()}
    if isinstance(value, list):
        return [mixed(v, owner, own) for v in value]
    if isinstance(value, str) and value[:1] in ("$", "@"):
        return (owner if value[0] == "$" else own).ids[value[1:]]
    return value


async def drafts(w: World) -> World:
    """The same organization with fresh, still editable records in place of the approved ones."""
    out = World(w.name, w.api, w.session, dict(w.ids), w.ctx)
    changes: dict[str, dict[str, Any]] = {
        "contract": {"number": "K-3"},
        "budget": {"revision_of": w.ids["budget"]},
        "payment": {"allocations": []},
        "cheque": {"direction": "received", "payment_id": None},
    }
    for step in STEPS:
        name = next(iter(step.save), "")
        if name in (*changes, "expense", "request", "quote", "order"):
            body = w.fill(step.body) | changes.get(name, {})
            if name == "quote":
                body |= {"request_id": out.ids["request"], "lines": [
                    {"request_line_id": out.ids["request_line"], "unit_price": "1"}]}  # fmt: skip
            r = await send(w.api, step.method, url(step.path, w), body)
            assert r.status_code == 201, (step.path, r.text)
            out.ids |= {key: dig(r.json(), where) for key, where in step.save.items()}
            if name == "request":
                await out.approve("procurement.request", "request")
    again = next(s for s in STEPS if s.path == "/procurement/requests")
    r = await send(w.api, again.method, url(again.path, w), w.fill(again.body))
    out.ids["request"] = dig(r.json(), "request.id")
    return out


async def test_changes_cannot_point_at_another_organization(owner: World, stranger: World) -> None:
    before = await state(owner.session, owner)
    problems: list[str] = []
    fresh = await drafts(stranger)
    own = World(stranger.name, stranger.api, stranger.session, dict(stranger.ids))
    own.ids |= {n: fresh.ids[n] for n in ("order_line", "payment", "request_line")}
    for method, path, body in REFERENCES:
        target, data = url(path, fresh), jpeg("x") if path == "/files" else None
        r = await send(own.api, method, target, mixed(body, owner, own), data)
        if r.status_code < 400:
            problems.append(f"{method} {path} {body}: {r.status_code}")
        # Control: refused because of the foreign id, not because the request is wrong.
        async with owner.session.begin_nested() as undo:
            if body.get("revision_of"):  # one open budget at a time
                await owner.session.execute(
                    text("UPDATE core_document SET status = 'cancelled' WHERE entity_id = :e"),
                    {"e": fresh.ids["budget"]})  # fmt: skip
            r = await send(own.api, method, target, mixed(body, own, own), data)
            await undo.rollback()
        if r.status_code >= 400:
            problems.append(f"control {method} {path} {body}: {r.status_code} {r.text}")
    assert not problems, "\n".join(problems)
    assert await state(owner.session, owner) == before


async def test_member_of_another_project_is_refused(owner: World) -> None:
    session, org = owner.session, uuid.UUID(owner.ids["org"])
    other = Project(org_id=org, code="P2", name="Örnek İkinci Proje")
    session.add(other)
    await session.flush()
    roles = ("editor", "approver", "finance", "purchasing", "site")
    await create_user(session, org, email="uye@example.invalid", display_name="Örnek Üye",
                      password="uzun-ve-guclu-parola",
                      project_roles=tuple((other.id, r) for r in roles))  # fmt: skip
    await login(owner.api, "uye@example.invalid")
    before = await state(session, owner)
    # Company cards, cost codes and the caller's own things belong to the whole organization.
    shared = ("party", "contact", "supplier_document", "view")
    assert await refused_everywhere(owner, shared) == []

    problems: list[str] = []
    for method, path, operation in endpoints(owner.api):
        if method != "get" or path.startswith("/auth/oidc"):
            continue
        names = [path_id(path, p) for p in re.findall(r"\{(\w+)\}", path)]
        if any(n not in shared for n in names):
            continue
        fixed = {"before": "2027-01-01", "list_key": "contract.contracts"}
        required = [q["name"] for q in operation.get("parameters", [])
                    if q["in"] == "query" and q["required"]]  # fmt: skip
        optional = [q["name"] for q in operation.get("parameters", [])
                    if q["in"] == "query" and q["name"] == "project_id"]  # fmt: skip
        for scope in ({}, {"project_id": owner.ids["project"]}) if optional else ({},):
            params: dict[str, str] = {
                n: fixed.get(n) or owner.ids[QUERY_IDS.get(n) or path_id("", n)] for n in required
            } | scope
            r = await owner.api.get(url(path, owner), params=params)
            open_ = (*shared, "org", "code", "cost_code")
            if path == "/approvals/people":  # colleagues to choose a deputy from
                open_ += ("user", "admin_user")
            found = leaks(r, owner, str(params), open_)
            if found or r.status_code >= 500 or (scope and AMOUNT[:7] in readable(r)):
                problems.append(f"{path} {params}: {r.status_code} {found}")
    assert not problems, "\n".join(problems)
    after = await state(session, owner)
    assert {t for t in after if after[t] != before[t]} == set()


async def test_amounts_stay_hidden_without_the_permission(owner: World) -> None:
    session = owner.session
    await create_user(session, uuid.UUID(owner.ids["org"]), email="saha@example.invalid",
                      display_name="Örnek Saha", password="uzun-ve-guclu-parola",
                      project_roles=((uuid.UUID(owner.ids["project"]), "site"),))  # fmt: skip
    # The site role plus every read permission except the ones about amounts.
    await session.execute(text("""
        INSERT INTO core_role_permission (role_id, permission)
        SELECT r.id, p.permission
        FROM core_role r, (SELECT DISTINCT permission FROM core_role_permission) p
        WHERE r.org_id = :o AND r.code = 'site' AND p.permission LIKE '%.read'
          AND p.permission NOT IN ('core.amounts.read', 'cost.read')  -- cost is amounts (D-114)
          AND NOT EXISTS (SELECT 1 FROM core_role_permission x
                          WHERE x.role_id = r.id AND x.permission = p.permission)"""),
        {"o": owner.ids["org"]})  # fmt: skip
    await login(owner.api, "saha@example.invalid")
    problems: list[str] = []
    answered = 0
    for method, path, operation in endpoints(owner.api):
        if method != "get" or path.startswith("/auth/oidc"):
            continue
        fixed = {"before": "2027-01-01", "list_key": "contract.contracts"}
        params = {q["name"]: fixed.get(q["name"])
                  or owner.ids[QUERY_IDS.get(q["name"]) or path_id("", q["name"])]
                  for q in operation.get("parameters", [])
                  if q["in"] == "query" and q["required"]}  # fmt: skip
        r = await owner.api.get(url(path, owner), params=params)
        answered += r.status_code == 200
        if MONEY.search(readable(r)) or r.status_code >= 500:
            problems.append(f"{path}: {r.status_code}")
    assert not problems, "\n".join(problems) and answered > 40
