"""Many people at once: real API process, real HTTP, the large data of scripts/volume.py.

    uv run python scripts/volume.py            # makes the data (once)
    uv run python scripts/load.py [--users 50] [--seconds 20] [--max-p95 0]

Every virtual user opens screens (each screen's requests go out together, like a browser), and
some save records and export to Excel. Errors, or a p95 above `--max-p95` ms, exit 1.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import random
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx
from sqlalchemy import text
from sqlalchemy.engine import make_url

from buildowl.core.config import database_url
from buildowl.core.db import make_engine

sys.path.insert(0, str(Path(__file__).parent))
from volume import EMAIL, PASSWORD

SCREENS = (  # (weight, name, requests)
    (6, "dashboard", ("contract/summary?project_id={p}", "contract/summary/monthly?project_id={p}",
                      "contract/warnings?project_id={p}", "finance/cash-flow?project_id={p}")),
    (6, "claims", ("contract/claims?project_id={p}&limit=100", "views?list_key=contract.claims")),
    (4, "contract", ("contract/contracts/{contract}", "documents/{doc}/history")),
    (4, "payments", ("finance/payments?project_id={p}&limit=100", "parties")),
    (3, "photos", ("site/photos?project_id={p}",)),
    (3, "reports", ("site/reports?project_id={p}&limit=100",)),
    (2, "cost", ("cost/summary?project_id={p}",)),
    (2, "approvals", ("approvals/pending", "notifications")),
    (3, "save", ()),
    (1, "excel", ("contract/export/claims.xlsx?project_id={p}",)),
)  # fmt: skip


async def user(
    client: httpx.AsyncClient, ids: dict[str, str], until: float, think: float,
    times: dict[str, list[float]], errors: Counter[str],
) -> None:  # fmt: skip
    async def call(method: str, path: str, **kwargs: object) -> None:
        try:
            r = await client.request(method, "/api/v1/" + path, **kwargs)  # type: ignore[arg-type]
            if r.status_code >= 400:
                errors[f"{path.split('?')[0]} {r.status_code} {r.text[:80]}"] += 1
        except httpx.HTTPError as exc:
            errors[f"{path.split('?')[0]} {type(exc).__name__}"] += 1

    await asyncio.sleep(random.random() * think)
    while time.perf_counter() < until:
        _, name, paths = random.choices(SCREENS, [s[0] for s in SCREENS])[0]
        start = time.perf_counter()
        if name == "save":
            await call("POST", "site/punch", json={"project_id": ids["p"], "title": "Örnek yük"})
        await asyncio.gather(*(call("GET", p.format(**ids)) for p in paths),
                             call("GET", "notifications/unread-count"))  # fmt: skip
        times[name].append((time.perf_counter() - start) * 1000)
        await asyncio.sleep(random.uniform(0.5, 1.5) * think)


async def run(args: argparse.Namespace, url: str) -> int:
    engine = make_engine(url)
    async with engine.connect() as conn:
        p = await conn.scalar(text("SELECT id FROM core_project WHERE code = 'EV1'"))
        row = (await conn.execute(text(
            "SELECT entity_id, id FROM core_document WHERE project_id = :p "
            "AND doc_type = 'contract.contract' LIMIT 1"), {"p": p})).one()  # fmt: skip
    await engine.dispose()
    ids = {"p": str(p), "contract": str(row[0]), "doc": str(row[1])}
    times: dict[str, list[float]] = defaultdict(list)
    errors: Counter[str] = Counter()
    limits = httpx.Limits(max_connections=None)
    base = f"http://127.0.0.1:{args.port}"
    async with httpx.AsyncClient(base_url=base, limits=limits, timeout=60) as client:
        for _ in range(100):
            try:
                await client.get("/api/v1/health")
                break
            except httpx.HTTPError:
                await asyncio.sleep(0.2)
        login = {"email": EMAIL, "password": PASSWORD}
        (await client.post("/api/v1/auth/login", json=login)).raise_for_status()
        until = time.perf_counter() + args.seconds
        await asyncio.gather(*(user(client, ids, until, args.think, times, errors)
                               for _ in range(args.users)))  # fmt: skip
    every = sorted(t for ts in times.values() for t in ts)
    p95 = every[int(len(every) * 0.95)]
    print(f"users={args.users} screens={len(every)} ({len(every) / args.seconds:.1f}/s)  "
          f"median={statistics.median(every):.0f} ms  p95={p95:.0f} ms  max={every[-1]:.0f} ms  "
          f"errors={sum(errors.values())}")  # fmt: skip
    for name, ts in sorted(times.items(), key=lambda kv: -max(kv[1])):
        ts.sort()
        print(f"  {name:10} n={len(ts):4}  median={statistics.median(ts):6.0f}  "
              f"p95={ts[int(len(ts) * 0.95)]:6.0f}")  # fmt: skip
    for text_, n in errors.most_common(5):
        print(f"  ERROR x{n}: {text_}")
    return 1 if errors or (args.max_p95 and p95 > args.max_p95) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Many virtual users on a large organization")
    parser.add_argument("--users", type=int, default=50)
    parser.add_argument("--seconds", type=float, default=20)
    parser.add_argument("--think", type=float, default=5, help="seconds between screens")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--max-p95", type=float, default=0)
    parser.add_argument("--port", type=int, default=8077)
    args = parser.parse_args()
    base = make_url(database_url())
    url = base.set(database=f"{base.database}_volume").render_as_string(hide_password=False)
    env = {**os.environ, "BUILDOWL_DATABASE_URL": url, "BUILDOWL_COOKIE_SECURE": "0"}
    cmd = ["buildowl", "api", "--port", str(args.port), "--workers", str(args.workers)]
    with open(os.environ.get("LOAD_LOG", os.devnull), "w") as log:
        server = subprocess.Popen(cmd, env=env, stdout=log, stderr=log)
        try:
            return asyncio.run(run(args, url))
        finally:
            server.terminate()
            server.wait(20)


if __name__ == "__main__":
    sys.exit(main())
