"""Fictional records for trying the program out (`buildowl demo`, D-169): one housing project
with something on every screen, dated around `today`. Every figure is made by the services.

Loaded only into an organization without records, so demo and real data never mix.
Cross-module on purpose, so it lives outside `buildowl/modules` (like the CLI)."""

from __future__ import annotations

import io
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from PIL import Image, ImageDraw
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.cheque import ChequeDirection, ChequeStatus
from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.db import Base
from buildowl.core.models import CostCode, Location, Org, Party, Project, WorkItem
from buildowl.core.modules import load_modules
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.registry import registry
from buildowl.core.storage import ObjectStore
from buildowl.modules.contract import closeout
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import (
    ClaimCreate,
    ContractCreate,
    ExtraWorkCreate,
)
from buildowl.modules.cost import service as cost
from buildowl.modules.cost.schemas import BudgetCreate, ExpenseCreate
from buildowl.modules.finance import cheques
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.schemas import ChequeCreate, ChequeMove, PaymentCreate
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import (
    DeliveryCreate,
    OrderCreate,
    QuoteCreate,
    RequestCreate,
)
from buildowl.modules.schedule import service as schedule
from buildowl.modules.schedule.schemas import ActivityIn, DependencyIn, PlanIn
from buildowl.modules.site import punch
from buildowl.modules.site import service as site
from buildowl.modules.site.schemas import (
    DailyReportCreate,
    PhotoMeta,
    PunchCreate,
    PunchTransition,
)
from buildowl.modules.supplier import service as supplier
from buildowl.modules.supplier.schemas import (
    ContactIn,
    EvaluationIn,
    ProfileIn,
    SupplierDocumentIn,
)

D = Decimal
NOTE = "demo"
# Core tables that hold work; the other core tables are set-up (users, roles, parameters, codes).
CORE_RECORDS = ("core_document", "core_party", "core_location", "core_work_item",
                "core_attachment")  # fmt: skip


class NotEmpty(Exception):
    """The organization already holds records (or several projects)."""


@dataclass
class Demo:
    session: AsyncSession
    ctx: ServiceContext
    project: uuid.UUID
    today: date
    party: dict[str, uuid.UUID] = field(default_factory=dict[str, uuid.UUID])
    code: dict[str, uuid.UUID] = field(default_factory=dict[str, uuid.UUID])
    place: dict[str, uuid.UUID] = field(default_factory=dict[str, uuid.UUID])
    item: dict[str, uuid.UUID] = field(default_factory=dict[str, uuid.UUID])

    def ago(self, days: int) -> date:
        return self.today - timedelta(days=days)

    def month_end(self, back: int) -> date:
        """Last day of the month `back` months ago (1 = last month)."""
        day = self.today
        for _ in range(back):
            day = day.replace(day=1) - timedelta(days=1)
        return day

    async def approve(self, code: str, entity_id: uuid.UUID) -> None:
        doc = await documents.get_document(self.session, self.ctx, code, entity_id)
        await documents.import_approved(self.session, self.ctx, doc, NOTE)


async def only_project(session: AsyncSession, org: Org) -> Project:
    """The organization's one project; raises NotEmpty when it holds any record."""
    projects = list(await session.scalars(select(Project).where(Project.org_id == org.id)))
    if len(projects) != 1:
        raise NotEmpty(f"{len(projects)} projects")
    for table in Base.metadata.sorted_tables:
        if "org_id" not in table.c:
            continue
        if table.name.startswith("core_") and table.name not in CORE_RECORDS:
            continue
        if await session.scalar(select(exists().where(table.c.org_id == org.id))):
            raise NotEmpty(table.name)
    return projects[0]


async def load(session: AsyncSession, store: ObjectStore, org: Org, today: date) -> Project:
    load_modules()
    project = await only_project(session, org)
    perms = {p.name for m in registry.modules.values() for p in m.permissions} | {AMOUNTS_READ}
    ctx = ServiceContext(org_id=org.id, user_id=None, org_permissions=frozenset(perms))
    demo = Demo(session, ctx, project.id, today)
    await _setup(demo)
    await _suppliers(demo)
    await _contracts(demo)
    await _purchasing(demo)
    await _costs(demo)
    await _schedule(demo)
    await _site(demo, store)
    await session.flush()
    return project


async def _setup(demo: Demo) -> None:
    session, org = demo.session, demo.ctx.org_id
    codes = {
        c.code: c for c in await session.scalars(select(CostCode).where(CostCode.org_id == org))
    }
    tree = (
        ("INS", "İnşaat", ("Kaba yapı", "İnce işler")),
        ("MEK", "Mekanik", ("Sıhhi tesisat", "Isıtma ve havalandırma")),
        ("ELK", "Elektrik", ("Kuvvetli akım", "Zayıf akım")),
    )
    for order, (root, name, children) in enumerate(tree):
        parent = codes.get(root)
        if parent is None:
            parent = CostCode(org_id=org, code=root, name=name, sort_order=order)
            session.add(parent)
            await session.flush()
        demo.code[root] = parent.id
        for n, child in enumerate(children, 1):
            code = f"{root}.{n:02}"
            row = codes.get(code)
            if row is None:
                row = CostCode(org_id=org, code=code, name=child, parent_id=parent.id,
                               sort_order=n)  # fmt: skip
                session.add(row)
                await session.flush()
            demo.code[code] = row.id

    parties = (
        ("kaba", "Örnek Kaba Yapı Ltd. Şti.", "subcontractor"),
        ("mekanik", "Örnek Mekanik A.Ş.", "subcontractor"),
        ("elektrik", "Örnek Elektrik Ltd. Şti.", "subcontractor"),
        ("demir", "Örnek Demir Çelik Tic.", "supplier"),
        ("beton", "Örnek Hazır Beton A.Ş.", "supplier"),
        ("yalitim", "Örnek Yalıtım Malzemeleri", "supplier"),
        ("musteri", "Örnek Konut Müşterisi", "client"),
    )
    for n, (key, name, role) in enumerate(parties, 1):
        party = Party(org_id=org, name=name, roles=[role], tax_no=f"000000000{n}",
                      phone=f"0000 000 00 0{n}", email=f"firma{n}@example.invalid")  # fmt: skip
        session.add(party)
        await session.flush()
        demo.party[key] = party.id

    for order, block in enumerate(("A", "B")):
        parent_place = Location(org_id=org, project_id=demo.project, code=f"BL-{block}",
                                name=f"Blok {block}", kind="block", sort_order=order)  # fmt: skip
        session.add(parent_place)
        await session.flush()
        demo.place[block] = parent_place.id
        for n, floor in enumerate(("Zemin kat", "1. kat", "2. kat", "3. kat")):
            place = Location(org_id=org, project_id=demo.project, code=f"{block}-{n}", name=floor,
                             kind="floor", parent_id=parent_place.id, sort_order=n)  # fmt: skip
            session.add(place)
            await session.flush()
            demo.place[f"{block}-{n}"] = place.id

    items = (
        ("IM-01", "Kazı ve iksa", "m3", 8500, "INS.01"),
        ("IM-02", "Temel betonu", "m3", 1200, "INS.01"),
        ("IM-03", "Betonarme karkas", "m2", 9600, "INS.01"),
        ("IM-04", "Duvar ve sıva", "m2", 14000, "INS.02"),
        ("IM-05", "Sıhhi tesisat", "ad", 96, "MEK.01"),
        ("IM-06", "Elektrik tesisatı", "ad", 96, "ELK.01"),
    )
    for code, name, unit, quantity, cost_code in items:
        item = WorkItem(org_id=org, project_id=demo.project, code=code, name=name, unit=unit,
                        quantity=D(quantity), cost_code_id=demo.code[cost_code])  # fmt: skip
        session.add(item)
        await session.flush()
        demo.item[code] = item.id


async def _suppliers(demo: Demo) -> None:
    session, ctx = demo.session, demo.ctx
    rows = (  # (party, categories, scores, days until its insurance ends)
        ("kaba", ["Kaba yapı"], (4, 4, 3, 5), 200),
        ("mekanik", ["Mekanik tesisat"], (5, 4, 4, 4), 20),
        ("elektrik", ["Elektrik tesisatı"], (3, 2, 4, 3), -10),
        ("demir", ["Demir", "Hırdavat"], (4, 5, 4, 4), 150),
        ("beton", ["Beton"], (5, 3, 4, 4), 90),
        ("yalitim", ["Yalıtım"], (4, 4, 5, 3), 300),
    )
    criteria = await supplier.criteria(session, ctx.org_id)
    for key, categories, scores, days in rows:
        party = demo.party[key]
        await supplier.put_profile(session, ctx, party, ProfileIn(
            tax_office="Örnek V.D.", payment_terms="30 gün", categories=categories))  # fmt: skip
        await supplier.add_contact(session, ctx, party, ContactIn(
            name="Örnek Yetkili", title="Proje sorumlusu", phone="0000 000 00 00"))  # fmt: skip
        await supplier.add_document(session, ctx, party, SupplierDocumentIn(
            kind="insurance", reference="ORNEK-1", issued_on=demo.ago(330),
            valid_until=demo.today + timedelta(days=days)))  # fmt: skip
        await supplier.add_evaluation(session, ctx, party, EvaluationIn(
            project_id=demo.project, evaluated_on=demo.ago(15), note="Örnek değerlendirme",
            scores={c: scores[n % len(scores)] for n, c in enumerate(criteria)}))  # fmt: skip


async def _pay(demo: Demo, party: str, day: date, amount: str, kind: str, target: uuid.UUID,
               method: str = "transfer") -> uuid.UUID:  # fmt: skip
    payment = await finance.create_payment(demo.session, demo.ctx, PaymentCreate.model_validate({
        "project_id": demo.project, "party_id": demo.party[party], "payment_date": day,
        "amount": amount, "method": method,
        "allocations": [{"kind": kind, "target_id": target, "amount": amount}],
    }))  # fmt: skip
    await demo.approve(finance.PAYMENT_DOC, payment.id)
    return payment.id


async def _contracts(demo: Demo) -> None:
    session, ctx = demo.session, demo.ctx
    rows = (  # (number, party, unit, amount, advance, monthly gross from the oldest, paid share,
        # days until its end)
        ("SZ-01", "kaba", "INS.01", "12000000", "1200000",
         ("900000", "1350000", "1600000", "1450000"), (100, 100, 60, 0), 360),
        ("SZ-02", "mekanik", "MEK.01", "4800000", "0",
         ("320000", "410000", "380000"), (100, 50, 0), 300),
        ("SZ-03", "elektrik", "ELK.01", "3600000", "360000",
         ("240000", "300000"), (100, 0), -6),
    )  # fmt: skip
    start = demo.month_end(6)
    for number, party, unit, amount, advance, claims, paid, left in rows:
        made = await contract.create_contract(session, ctx, ContractCreate(
            project_id=demo.project, number=number, party_id=demo.party[party],
            unit_id=demo.code[unit], amount=D(amount), advance=D(advance),
            contract_date=start,
            site_handover_date=start + timedelta(days=7),
            end_date=demo.today + timedelta(days=left),
            special_terms="Örnek sözleşme koşulları"))  # fmt: skip
        await demo.approve(contract.CONTRACT_DOC, made.id)
        if D(advance):
            await _pay(demo, party, start + timedelta(days=10), advance, "advance", made.id)
        for n, gross in enumerate(claims):
            end = demo.month_end(len(claims) - n)
            claim = await contract.record_claim(
                session, ctx, made.id, ClaimCreate(period_end=end, gross=D(gross))
            )
            await demo.approve(contract.CLAIM_DOC, claim.id)
            if not paid[n]:
                continue
            targets = await finance.open_targets(session, ctx, demo.project, demo.party[party])
            [due] = [left for target, _, left in targets if target.id == claim.id]
            if paid[n] < 100:  # part of it, in round thousands
                due = (due * paid[n] / 100).quantize(D("1E3"))
            day = min(end + timedelta(days=20), demo.ago(1))
            by_cheque = party == "kaba" and paid[n] < 100
            payment = await _pay(demo, party, day, f"{due:.2f}", "claim", claim.id,
                                 "cheque" if by_cheque else "transfer")  # fmt: skip
            if by_cheque:
                await cheques.create_cheque(session, ctx, ChequeCreate(
                    direction=ChequeDirection.ISSUED, project_id=demo.project, bank="Örnek Banka",
                    cheque_no="0000101", drawer="Örnek Kuruluş", party_id=demo.party[party],
                    due_date=demo.today + timedelta(days=25), amount=D(f"{due:.2f}"),
                    payment_id=payment))  # fmt: skip
        if party == "kaba":
            extra, _ = await closeout.create_extra_work(session, ctx, made.id, ExtraWorkCreate(
                order_date=demo.ago(40), amount=D("450000"),
                description="Örnek ilave istinat duvarı"))  # fmt: skip
            await demo.approve(contract.EXTRA_DOC, extra.id)
        if party == "mekanik":  # one waits for approval, one is still a draft
            waiting = await contract.record_claim(session, ctx, made.id, ClaimCreate(
                period_end=demo.today, gross=D("295000")))  # fmt: skip
            await contract.submit_claim(session, ctx, waiting.id)
        if party == "elektrik":
            await contract.record_claim(session, ctx, made.id, ClaimCreate(
                period_end=demo.today, gross=D("180000")))  # fmt: skip
    draft = await contract.create_contract(session, ctx, ContractCreate(
        project_id=demo.project, number="SZ-04", party_id=demo.party["yalitim"],
        unit_id=demo.code["INS.02"], amount=D("950000"), contract_date=demo.today,
        end_date=demo.today + timedelta(days=120)))  # fmt: skip
    await contract.submit_contract(session, ctx, draft.id)

    for number, days, amount, status in (
        ("0000201", 12, "250000", None),
        ("0000202", 40, "250000", None),
        ("0000203", -20, "175000", ChequeStatus.PAID),
    ):
        cheque = await cheques.create_cheque(session, ctx, ChequeCreate(
            direction=ChequeDirection.RECEIVED, project_id=demo.project,
            bank="Örnek Banka", cheque_no=number, drawer="Örnek Konut Müşterisi",
            party_id=demo.party["musteri"],
            due_date=demo.today + timedelta(days=days), amount=D(amount)))  # fmt: skip
        if status is not None:
            await cheques.move_cheque(
                session, ctx, cheque.id, ChequeMove(status=status)
            )


async def _purchasing(demo: Demo) -> None:
    session, ctx = demo.session, demo.ctx
    steel = {"description": "Nervürlü inşaat demiri", "quantity": "60", "unit": "ton",
             "cost_code_id": demo.code["INS.01"], "work_item_id": demo.item["IM-03"]}  # fmt: skip
    wire = {**steel, "description": "Bağ teli", "quantity": "800", "unit": "kg"}
    request = await procurement.create_request(session, ctx, RequestCreate.model_validate({
        "project_id": demo.project, "request_date": demo.ago(45), "needed_by": demo.ago(20),
        "description": "Örnek karkas demiri", "lines": [steel, wire]}))  # fmt: skip
    await demo.approve(procurement.REQUEST_DOC, request.id)
    lines = await procurement.request_lines(session, request.id)
    quotes: list[uuid.UUID] = []
    for party, prices in (("demir", ("24500", "38.50")), ("yalitim", ("25200", "36.00"))):
        quote = await procurement.create_quote(session, ctx, QuoteCreate.model_validate({
            "request_id": request.id, "party_id": demo.party[party], "quote_date": demo.ago(40),
            "valid_until": demo.ago(10), "reference": "ORNEK-TK",
            "lines": [{"request_line_id": line.id, "unit_price": price}
                      for line, price in zip(lines, prices, strict=True)]}))  # fmt: skip
        quotes.append(quote.id)
    order = await procurement.create_order(session, ctx, OrderCreate(
        quote_id=quotes[0], order_date=demo.ago(35), delivery_due=demo.ago(15)))  # fmt: skip
    await demo.approve(procurement.ORDER_DOC, order.id)
    ordered = (await procurement.get_order(session, ctx, order.id)).lines
    for day, share in ((25, 2), (12, 4)):  # half, then a quarter: the rest is overdue
        await procurement.record_delivery(session, ctx, DeliveryCreate.model_validate({
            "order_id": order.id, "delivered_on": demo.ago(day), "waybill_no": f"ORNEK-{day}",
            "lines": [{"order_line_id": o.line.id, "quantity": o.line.quantity / share}
                      for o in ordered]}))  # fmt: skip
    await _pay(demo, "demir", demo.ago(10), "600000.00", "purchase_order", order.id)

    concrete = {"description": "C35 hazır beton", "quantity": "180", "unit": "m3",
                "unit_price": "3100", "cost_code_id": demo.code["INS.01"]}  # fmt: skip
    direct = await procurement.create_order(session, ctx, OrderCreate.model_validate({
        "project_id": demo.project, "party_id": demo.party["beton"], "order_date": demo.ago(3),
        "delivery_due": demo.today + timedelta(days=10), "lines": [concrete]}))  # fmt: skip
    await procurement.submit_order(session, ctx, direct.id)
    insulation = {"description": "Isı yalıtım levhası", "quantity": "2400", "unit": "m2",
                  "cost_code_id": demo.code["INS.02"]}  # fmt: skip
    open_request = await procurement.create_request(session, ctx, RequestCreate.model_validate({
        "project_id": demo.project, "request_date": demo.ago(2),
        "needed_by": demo.today + timedelta(days=30), "lines": [insulation]}))  # fmt: skip
    await procurement.submit_request(session, ctx, open_request.id)


async def _costs(demo: Demo) -> None:
    session, ctx = demo.session, demo.ctx
    amounts = {"INS.01": "14500000", "INS.02": "5200000", "MEK.01": "5000000",
               "MEK.02": "2100000", "ELK.01": "3500000", "ELK.02": "1100000"}  # fmt: skip
    budget = await cost.create_budget(session, ctx, BudgetCreate.model_validate({
        "project_id": demo.project, "description": "Örnek başlangıç bütçesi",
        "lines": [{"cost_code_id": demo.code[c], "amount": a} for c, a in amounts.items()],
    }))  # fmt: skip
    await demo.approve(cost.BUDGET_DOC, budget.id)
    expenses = (  # (days ago, code, party, text, net, approved)
        (70, "INS.01", "kaba", "Vinç kirası", "185000", True),
        (48, "INS.01", None, "Şantiye elektriği", "42500", True),
        (30, "INS.02", "yalitim", "Numune daire malzemesi", "68000", True),
        (18, "MEK.01", None, "Basınç testi", "24000", True),
        (4, "ELK.01", None, "Geçici aydınlatma", "31500", False),
    )
    for days, code, party, text, net, approved in expenses:
        expense = await cost.create_expense(session, ctx, ExpenseCreate(
            project_id=demo.project, expense_date=demo.ago(days), cost_code_id=demo.code[code],
            party_id=demo.party[party] if party else None, description=f"Örnek: {text}",
            net=D(net), vat_rate=D("0.20")))  # fmt: skip
        if approved:
            await demo.approve(cost.EXPENSE_DOC, expense.id)
        else:
            await cost.submit_expense(session, ctx, expense.id)


async def _schedule(demo: Demo) -> None:
    session, ctx = demo.session, demo.ctx
    start = demo.ago(150)
    await schedule.set_plan(session, ctx, PlanIn(project_id=demo.project, start_date=start))
    rows = (  # (code, name, working days, work item, actual start and finish in days ago)
        ("A10", "Kazı ve iksa", 25, "IM-01", 150, 112),
        ("A20", "Temel betonu", 20, "IM-02", 111, 80),
        ("A30", "Betonarme karkas", 60, "IM-03", 79, None),
        ("A40", "Duvar ve sıva", 55, "IM-04", None, None),
        ("A50", "Sıhhi tesisat", 45, "IM-05", None, None),
        ("A60", "Elektrik tesisatı", 45, "IM-06", None, None),
        ("A70", "Dış cephe yalıtımı", 30, None, None, None),
        ("A80", "Geçici kabul", 5, None, None, None),
    )
    made: dict[str, uuid.UUID] = {}
    for order, (code, name, days, item, began, ended) in enumerate(rows):
        activity = await schedule.create_activity(session, ctx, ActivityIn(
            project_id=demo.project, code=code, name=name, duration=days, sort_order=order,
            work_item_id=demo.item[item] if item else None,
            actual_start=demo.ago(began) if began else None,
            actual_finish=demo.ago(ended) if ended else None))  # fmt: skip
        made[code] = activity.id
    for before, after in (("A10", "A20"), ("A20", "A30"), ("A30", "A40"), ("A30", "A50"),
                          ("A30", "A60"), ("A40", "A70"), ("A50", "A80"), ("A60", "A80"),
                          ("A70", "A80")):  # fmt: skip
        await schedule.add_dependency(session, ctx, DependencyIn(
            predecessor_id=made[before], successor_id=made[after]))  # fmt: skip
    await schedule.save_baseline(session, ctx, demo.project)


def picture(storeys: int, shade: int) -> bytes:
    """A drawn building site; no photograph of a real place."""
    image = Image.new("RGB", (1280, 960), (150 + shade, 190, 225))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 760, 1280, 960), fill=(150, 125, 95))
    draw.rectangle((980, 160, 1000, 760), fill=(225, 165, 30))  # crane
    draw.rectangle((420, 160, 1140, 180), fill=(225, 165, 30))
    draw.line((560, 180, 560, 330), fill=(60, 60, 60), width=4)
    for n in range(storeys):
        top = 760 - (n + 1) * 95
        draw.rectangle((240, top, 860, top + 95), fill=(178, 178, 182), outline=(110, 110, 116),
                       width=6)  # fmt: skip
        for window in range(5):
            left = 275 + window * 118
            draw.rectangle((left, top + 28, left + 70, top + 78), fill=(96, 112, 132))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()


async def _site(demo: Demo, store: ObjectStore) -> None:
    session, ctx = demo.session, demo.ctx

    def noon(day: date) -> datetime:
        return datetime.combine(day, time(9), UTC)

    photos: list[uuid.UUID] = []
    shots = ((60, 1, "A", "IM-02", "temel"), (45, 2, "A-0", "IM-03", "karkas"),
             (30, 3, "A-1", "IM-03", "karkas"), (16, 4, "A-2", "IM-03", "karkas"),
             (8, 5, "A-3", "IM-03", "karkas"), (3, 2, "B-0", "IM-03", "karkas"),
             (1, 3, "B-1", "IM-03", "karkas"))  # fmt: skip
    for n, (days, storeys, place, item, tag) in enumerate(shots):
        photo, _ = await site.upload_photo(
            session, ctx, store, filename=f"ornek-{n + 1}.jpg", data=picture(storeys, n * 6),
            meta=PhotoMeta(project_id=demo.project, taken_at=noon(demo.ago(days)),
                           location_id=demo.place[place], work_item_id=demo.item[item],
                           tags=[tag], note="Örnek görsel"),
        )  # fmt: skip
        photos.append(photo.id)

    days = [d for d in range(30, 0, -1) if demo.ago(d).weekday() < 6]
    for n, back in enumerate(days):
        report = await site.create_report(session, ctx, DailyReportCreate.model_validate({
            "project_id": demo.project, "report_date": demo.ago(back),
            "weather": ("sunny", "cloudy", "rainy", "windy")[n % 4],
            "temp_min": 6 + n % 5, "temp_max": 14 + n % 7,
            "work_done": f"A Blok {n // 9 + 1}. kat kalıp, demir ve beton çalışması",
            "obstacles": "Yağış nedeniyle beton dökümü ertelendi" if n % 4 == 2 else None,
            "crew": [
                {"trade": "Kalıpçı", "headcount": 14 + n % 4, "party_id": demo.party["kaba"]},
                {"trade": "Demirci", "headcount": 9 + n % 3, "party_id": demo.party["kaba"]},
                {"trade": "Tesisatçı", "headcount": 4, "party_id": demo.party["mekanik"]},
            ],
            "equipment": [{"name": "Kule vinç", "quantity": 1},
                          {"name": "Beton pompası", "quantity": 1 + n % 2}],
            "progress": [
                {"work_item_id": demo.item["IM-01"], "percent": "100"},
                {"work_item_id": demo.item["IM-02"], "percent": "100"},
                {"work_item_id": demo.item["IM-03"], "percent": str(28 + n)},
                {"work_item_id": demo.item["IM-05"], "percent": str(n // 3)},
            ],
        }))  # fmt: skip
        if back > 2:
            await demo.approve(site.REPORT_DOC, report.id)
        else:
            await site.submit_report(session, ctx, report.id)

    items = (  # (title, place, firm, days until due, where it ends)
        ("Kolon yüzeyinde segregasyon", "A-1", "kaba", 7, "open"),
        ("Eksik pas payı takozu", "A-2", "kaba", -4, "open"),
        ("Tesisat rezervasyonu kaymış", "A-0", "mekanik", 5, "resolved"),
        ("Geçici korkuluk eksik", "B-1", "kaba", -12, "closed"),
        ("Pano önü malzeme ile kapalı", "B-0", "elektrik", 3, "open"),
    )
    for n, (title, place, party, due, end) in enumerate(items):
        made = await punch.create_item(session, ctx, PunchCreate(
            project_id=demo.project, title=f"Örnek: {title}", location_id=demo.place[place],
            work_item_id=demo.item["IM-03"], party_id=demo.party[party],
            due_date=demo.today + timedelta(days=due), photo_ids=[photos[n + 1]]))  # fmt: skip
        if end != "open":
            await punch.transition(
                session, ctx, made.id, PunchTransition(to="resolved", note="Düzeltildi")
            )
        if end == "closed":
            await punch.transition(session, ctx, made.id, PunchTransition(to="closed"))
