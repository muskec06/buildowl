"""Measure every GET endpoint on a large, fictional organization.

    uv run python scripts/volume.py [--projects 10] [--factor 20] [--max-ms 0] [--max-queries 0]

Uses its own database (`<name>_volume`, dropped and recreated). A small set of records is made by
the services, so the figures are real; SQL then multiplies them inside the project (`--factor`)
and across projects (`--projects`). With limits given, exits 1 when an endpoint exceeds one.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
import uuid
from datetime import date, timedelta
from decimal import Decimal as D
from typing import Any

import asyncpg
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Table, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from buildowl.app import create_app
from buildowl.assistant_eval import EvalData, build
from buildowl.core import documents
from buildowl.core.config import alembic_ini, database_url
from buildowl.core.context import ServiceContext
from buildowl.core.db import Base, make_engine
from buildowl.core.models import Location, Party, WorkItem
from buildowl.core.storage import MemoryStore
from buildowl.core.users import create_user
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import ClaimCreate
from buildowl.modules.cost import service as cost
from buildowl.modules.cost.schemas import ExpenseCreate
from buildowl.modules.finance import cheques
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.schemas import ChequeCreate, PaymentCreate
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import OrderCreate, RequestCreate
from buildowl.modules.schedule import service as schedule
from buildowl.modules.schedule.schemas import ActivityIn
from buildowl.modules.site import punch
from buildowl.modules.site import service as site
from buildowl.modules.site.schemas import DailyReportCreate, PunchCreate

EMAIL, PASSWORD = "hacim@example.invalid", "uzun-ve-guclu-parola"
REPORTS, PHOTOS = 40, 1000  # made once, then multiplied
STRUCTURE = ("core_location", "core_work_item")
ONCE = ("cost_budget", "cost_budget_line", "schedule_plan")  # one live record per project
# References without a foreign key; other uuid columns are copied unless their target is copied.
LOOSE = {("core_document", "entity_id"), ("core_attachment", "entity_id"),
         ("finance_allocation", "target_id"), ("finance_allocation", "contract_id")}  # fmt: skip


async def base_records(session: AsyncSession, data: EvalData) -> None:
    """One project's records, through the services."""
    org, project = data.ctx.org_id, data.project_id
    ctx = ServiceContext(org_id=org, user_id=None, org_permissions=data.ctx.org_permissions)

    async def approve(code: str, entity_id: uuid.UUID) -> None:
        doc = await documents.get_document(session, ctx, code, entity_id)
        await documents.import_approved(session, ctx, doc, "volume")

    [party, unit] = (
        await session.execute(
            text("SELECT party_id, unit_id FROM contract_contract WHERE id = :c"),
            {"c": data.refs["contract_01"]},
        )
    ).one()
    locations = [Location(org_id=org, project_id=project, code=f"L{i}", name=f"Örnek Kat {i}")
                 for i in range(10)]  # fmt: skip
    items = [WorkItem(org_id=org, project_id=project, code=f"W{i:03}", name=f"Örnek imalat {i}",
                      unit="m2", quantity=D(1000), cost_code_id=unit)
             for i in range(40)]  # fmt: skip
    session.add_all([*locations, *items])
    session.add_all([Party(org_id=org, name=f"Örnek Firma {i:03}") for i in range(300)])
    await session.flush()

    for key in ("contract_01", "contract_02", "contract_03"):
        contract_id = uuid.UUID(data.refs[key])
        owner = await session.scalar(
            text("SELECT party_id FROM contract_contract WHERE id = :c"), {"c": contract_id}
        )
        for month in range(20):
            claim = await contract.record_claim(session, ctx, contract_id, ClaimCreate(
                period_end=date(2027 + month // 12, month % 12 + 1, 28),
                gross=D("20000.00")))  # fmt: skip
            await approve(contract.CLAIM_DOC, claim.id)
            if month >= 15:
                continue
            payment = await finance.create_payment(session, ctx, PaymentCreate.model_validate({
                "project_id": project, "party_id": owner, "payment_date": "2027-06-01",
                "amount": "5000.00", "method": "cheque" if month < 5 else "transfer",
                "allocations": [{"kind": "claim", "target_id": claim.id, "amount": "5000.00"}],
            }))  # fmt: skip
            await approve(finance.PAYMENT_DOC, payment.id)
            if month < 5:
                await cheques.create_cheque(session, ctx, ChequeCreate(
                    direction="issued", project_id=project, bank="Örnek Banka",
                    cheque_no=f"{key[-1]}{month}", drawer="Örnek", party_id=owner,
                    due_date=date(2027, 7, 1) + timedelta(days=month), amount=D("5000.00"),
                    payment_id=payment.id))  # fmt: skip
    await contract.submit_claim(session, ctx, uuid.UUID(data.refs["claim_elk_2"]))

    for i in range(25):
        line = {"description": f"Örnek malzeme {i}", "quantity": "10", "unit": "ad",
                "cost_code_id": unit}  # fmt: skip
        request = await procurement.create_request(session, ctx, RequestCreate.model_validate(
            {"project_id": project, "request_date": "2027-01-05",
             "lines": [line] * 4}))  # fmt: skip
        await approve(procurement.REQUEST_DOC, request.id)
        order = await procurement.create_order(session, ctx, OrderCreate.model_validate(
            {"project_id": project, "party_id": party, "order_date": "2027-01-10",
             "lines": [{**line, "unit_price": "125.50"}] * 4}))  # fmt: skip
        await approve(procurement.ORDER_DOC, order.id)
        expense = await cost.create_expense(session, ctx, ExpenseCreate.model_validate(
            {"project_id": project, "expense_date": "2027-01-15", "cost_code_id": unit,
             "description": f"Örnek gider {i}", "net": "1500.00", "vat_rate": "0.20"}))  # fmt: skip
        await approve(cost.EXPENSE_DOC, expense.id)
        await punch.create_item(session, ctx, PunchCreate(
            project_id=project, title=f"Örnek eksik {i}",
            location_id=locations[i % 10].id))  # fmt: skip
        if i < 12:
            await schedule.create_activity(session, ctx, ActivityIn(
                project_id=project, code=f"B{i:02}", name=f"Örnek aktivite {i}", duration=10,
                work_item_id=items[i].id, sort_order=10 + i))  # fmt: skip

    for day in range(REPORTS):
        report = await site.create_report(session, ctx, DailyReportCreate.model_validate({
            "project_id": project, "report_date": date(2023, 1, 1) + timedelta(days=day),
            "work_done": "Örnek çalışma",
            "crew": [{"trade": f"Örnek ekip {n}", "headcount": 8} for n in range(5)],
            "equipment": [{"name": f"Örnek makine {n}", "quantity": 1} for n in range(3)],
            "progress": [{"work_item_id": items[(day + n) % 40].id, "percent": str(day)}
                         for n in range(5)],
        }))  # fmt: skip
        await approve(site.REPORT_DOC, report.id)
    await session.flush()
    await session.execute(text("""
        WITH p AS (
          INSERT INTO site_photo (id, org_id, project_id, taken_at, location_id, tags,
                                  source_sha256)
          SELECT gen_random_uuid(), :org, :project,
                 timestamptz '2023-01-01 09:00+03' + n * interval '1 hour', :location,
                 ARRAY['örnek'], md5(n::text) || md5('x' || n)
          FROM generate_series(1, :n) n RETURNING *),
        a AS (
          INSERT INTO core_attachment (id, org_id, project_id, entity, entity_id, filename,
                                       content_type, size, sha256, storage_key)
          SELECT gen_random_uuid(), org_id, project_id, 'site.photo', id, 'ornek.jpg',
                 'image/jpeg', 200000, source_sha256, 'ornek/' || id FROM p RETURNING *)
        SELECT count(*) FROM a"""),
        {"org": org, "project": project, "location": locations[0].id, "n": PHOTOS})  # fmt: skip
    await session.execute(
        text("""
        UPDATE site_photo p SET attachment_id = a.id
        FROM core_attachment a WHERE a.entity_id = p.id""")
    )


def copy_sql(table: Table, copied: set[str], unique: dict[str, str], where: str) -> str:
    """INSERT … SELECT copying each row for k = 1…:n; ids become md5(id, pass, k)."""

    def moved(column: str) -> str:
        return f"md5(t.{column}::text || :pass || k)::uuid"

    names: list[str] = []
    values: list[str] = []
    for c in table.columns:
        if table.name == "core_audit_log" and c.name == "id":
            continue  # sequence
        target = next((fk.column.table.name for fk in c.foreign_keys), None)
        if table.name == "core_audit_log" and c.name == "entity_id":
            value = moved(c.name) + "::text"
        elif c.name in unique:
            value = unique[c.name]
        elif c.primary_key or target in copied or (table.name, c.name) in LOOSE:
            value = moved(c.name)
        else:
            value = f't."{c.name}"'
        names.append(f'"{c.name}"')
        values.append(value)
    return (f"INSERT INTO {table.name} ({', '.join(names)}) SELECT {', '.join(values)} "
            f"FROM {table.name} t CROSS JOIN generate_series(1, CAST(:n AS int)) k "
            f"WHERE {where}")  # fmt: skip


async def multiply(session: AsyncSession, project: uuid.UUID, factor: int, projects: int) -> None:
    tables = {t.name: t for t in Base.metadata.sorted_tables}

    def reaches(table: Table, roots: set[str]) -> bool:
        return any(fk.column.table.name in roots for fk in table.foreign_keys)

    records: set[str] = set()  # everything that hangs below a project
    for t in Base.metadata.sorted_tables:
        if reaches(t, {"core_project"} | records) and t.name not in ("core_membership",
                                                                     "core_parameter"):  # fmt: skip
            records.add(t.name)
    records.add("core_audit_log")
    for label, n, copied in (
        ("a", factor - 1, records - set(STRUCTURE) - set(ONCE)),
        ("b", projects - 1, records | {"core_project"}),
    ):
        if n < 1:
            continue
        suffix = f"|| '-{label}' || k"
        unique: dict[str, dict[str, str]] = {
            "core_project": {"code": f"t.code {suffix}"},
            "core_document": {"number": f"t.number {suffix}"},
        }
        if label == "a":
            unique |= {
                "contract_contract": {"number": f"t.number {suffix}"},
                "site_daily_report": {"report_date": f"t.report_date + k * {REPORTS}"},
                "site_photo": {"source_sha256": "md5(t.source_sha256 || k) || md5(k::text)",
                               "taken_at": f"t.taken_at + k * interval '{REPORTS} days'"},
                "site_punch_item": {"seq": "t.seq + k * 100"},
                "schedule_activity": {"code": f"t.code {suffix}"},
            }  # fmt: skip
        for name, table in tables.items():
            if name not in copied:
                continue
            where = "true"
            if name == "core_document" and label == "a":
                where = "t.doc_type <> 'cost.budget'"
            await session.execute(text(copy_sql(table, copied, unique.get(name, {}), where)),
                                  {"pass": label, "n": n})  # fmt: skip


async def prepare(engine: AsyncEngine, factor: int, projects: int) -> uuid.UUID:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        data = await build(session)
        await base_records(session, data)
        user = await create_user(session, data.ctx.org_id, email=EMAIL, display_name="Örnek",
                                 password=PASSWORD, org_roles=("admin",))  # fmt: skip
        await multiply(session, data.project_id, factor, projects)
        await session.execute(text("""
            INSERT INTO core_notification (id, org_id, user_id, kind, document_id, params)
            SELECT gen_random_uuid(), org_id, :u, 'approval.pending', id,
                   jsonb_build_object('number', number, 'doc_type', doc_type,
                                      'entity_id', entity_id)
            FROM core_document LIMIT 5000"""), {"u": user.id})  # fmt: skip
        await session.commit()
    async with engine.connect() as conn:
        await (await conn.execution_options(isolation_level="AUTOCOMMIT")).execute(
            text("VACUUM ANALYZE")
        )
    return data.project_id


ID_SQL = {  # path / required query parameter -> a record in the measured project
    "claim_id": "SELECT id FROM contract_claim WHERE project_id = :p LIMIT 1",
    "contract_id": "SELECT id FROM contract_contract WHERE project_id = :p LIMIT 1",
    "budget_id": "SELECT id FROM cost_budget WHERE project_id = :p LIMIT 1",
    "expense_id": "SELECT id FROM cost_expense WHERE project_id = :p LIMIT 1",
    "document_id": "SELECT id FROM core_document WHERE project_id = :p LIMIT 1",
    "cheque_id": "SELECT id FROM finance_cheque WHERE project_id = :p LIMIT 1",
    "payment_id": "SELECT id FROM finance_payment WHERE project_id = :p LIMIT 1",
    "party_id": "SELECT party_id FROM contract_contract WHERE project_id = :p LIMIT 1",
    "order_id": "SELECT id FROM procurement_order WHERE project_id = :p LIMIT 1",
    "request_id": "SELECT id FROM procurement_request WHERE project_id = :p LIMIT 1",
    "photo_id": "SELECT id FROM site_photo WHERE project_id = :p LIMIT 1",
    "report_id": "SELECT id FROM site_daily_report WHERE project_id = :p LIMIT 1",
    "item_id": "SELECT id FROM site_punch_item WHERE project_id = :p LIMIT 1",
}
SKIP = {  # no record to show, a redirect, or a stored file
    "/api/v1/auth/oidc/callback", "/api/v1/auth/oidc/start", "/api/v1/admin/status",
    "/api/v1/contract/closeout-records/{entity_id}", "/api/v1/procurement/quotes/{quote_id}",
    "/api/v1/files/{attachment_id}/content", "/api/v1/files/{attachment_id}/thumbnail",
}  # fmt: skip
# Answers put together from the screens of several modules: a constant number of queries each,
# whatever the number of records or projects.
COMBINED = {"/shell/projects/{project_id}/overview": 40}


async def measure(engine: AsyncEngine, project: uuid.UUID) -> list[tuple[float, int, int, str]]:
    values: dict[str, Any] = {"project_id": project, "before": "2024-01-01",
                              "list_key": "contract.contracts", "q": "örnek"}  # fmt: skip
    async with engine.connect() as conn:
        for name, sql in ID_SQL.items():
            values[name] = (await conn.execute(text(sql), {"p": project})).scalar_one()
    queries = 0

    def count(*_: Any) -> None:
        nonlocal queries
        queries += 1

    event.listen(engine.sync_engine, "before_cursor_execute", count)
    app = create_app(engine, MemoryStore())
    out: list[tuple[float, int, int, str]] = []
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://volume") as client:
        login = {"email": EMAIL, "password": PASSWORD}
        (await client.post("/api/v1/auth/login", json=login)).raise_for_status()
        for path, methods in app.openapi()["paths"].items():
            if "get" not in methods or path in SKIP:
                continue
            params = methods["get"].get("parameters", [])
            url = path
            for q in params:
                if q["in"] == "path":
                    url = url.replace("{" + q["name"] + "}", str(values[q["name"]]))
            query = {q["name"]: values[q["name"]] for q in params
                     if q["in"] == "query" and q["required"]}  # fmt: skip
            variants = [query]
            if "project_id" in {q["name"] for q in params if not q["required"]}:
                variants.append({**query, "project_id": project})
            if {"q", "sort"} <= {q["name"] for q in params}:  # the whole organization, worst case
                variants.append({**query, "q": "örnek", "sort": "status"})
            if path == "/api/v1/files":
                variants = [{"entity": "site.photo", "entity_id": values["photo_id"]}]
            for variant in variants:
                times: list[float] = []
                size = before = 0
                for _ in range(3):
                    before, start = queries, time.perf_counter()
                    response = await client.get(url, params=variant)
                    times.append((time.perf_counter() - start) * 1000)
                    size = len(response.content)
                    if response.status_code != 200:
                        raise SystemExit(f"{path}: {response.status_code} {response.text[:300]}")
                label = path.removeprefix("/api/v1") + (
                    "" if variant == query else " ?q&sort" if "q" in variant else " ?project"
                )
                out.append((statistics.median(times), queries - before, size, label))
    return sorted(out, reverse=True)


async def recreate(url: str) -> None:
    target = make_url(url)
    conn = await asyncpg.connect(user=target.username, password=target.password, host=target.host,
                                 port=target.port or 5432, database="postgres")  # fmt: skip
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{target.database}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{target.database}"')
    finally:
        await conn.close()


async def main_async(args: argparse.Namespace, url: str) -> int:
    engine = make_engine(url)
    try:
        if not args.reuse:
            start = time.perf_counter()
            await prepare(engine, args.factor, args.projects)
            print(f"data ready in {time.perf_counter() - start:.0f} s")
        async with engine.connect() as conn:
            project = (await conn.execute(text(
                "SELECT id FROM core_project WHERE code = 'EV1'"))).scalar_one()  # fmt: skip
            counts = {t: (await conn.execute(text(f"SELECT count(*) FROM {t}"))).scalar_one()
                      for t in ("contract_claim", "finance_payment", "procurement_order",
                                "site_daily_report", "site_photo", "core_document",
                                "core_audit_log")}  # fmt: skip
        print("  ".join(f"{t}={n}" for t, n in counts.items()))
        rows = await measure(engine, project)
    finally:
        await engine.dispose()
    failed = 0
    print(f"{'ms':>8} {'queries':>8} {'KB':>7}  endpoint")
    for ms, queries, size, label in rows:
        over = bool(args.max_ms and ms > args.max_ms) or bool(
            args.max_queries and queries > COMBINED.get(label, args.max_queries)
        )
        failed += over
        print(f"{ms:8.0f} {queries:8} {size // 1024:7}  {label}{'  <-- over limit' * over}")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure GET endpoints on a large organization")
    parser.add_argument("--projects", type=int, default=10)
    parser.add_argument("--factor", type=int, default=20)
    parser.add_argument("--max-ms", type=float, default=0, help="fail above this median")
    parser.add_argument("--max-queries", type=int, default=0, help="fail above this count")
    parser.add_argument("--reuse", action="store_true", help="measure the data already there")
    args = parser.parse_args()
    base = make_url(database_url())
    url = base.set(database=f"{base.database}_volume").render_as_string(hide_password=False)
    if not args.reuse:
        asyncio.run(recreate(url))
        cfg = Config(str(alembic_ini()))
        cfg.attributes["database_url"] = url
        cfg.attributes["configure_logger"] = False
        command.upgrade(cfg, "head")
    return asyncio.run(main_async(args, url))


if __name__ == "__main__":
    sys.exit(main())
