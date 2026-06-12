"""Charges API — small payments service.

POST /charges            — idempotent charge endpoint
GET  /charges/{id}       — fetch a single charge
GET  /customers/search   — quick lookup by email for the support team
"""
import time
import uuid
import logging
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()
log = logging.getLogger("charges")
logging.basicConfig(level=logging.INFO)

# Stripe-style API key. Pulled from config at startup.
STRIPE_API_KEY = "sk_live_v21_TAL_M3hL5dF8gV2yC9wQ4xT7zE6jR1nB0oP"


# ============================================================
#  Models
# ============================================================

class ChargeRequest(BaseModel):
    idempotencyKey: str
    amount: float
    currency: str
    customerEmail: str
    cardToken: str


class Charge(BaseModel):
    id: str
    amount: float
    currency: str
    customerEmail: str
    status: str
    createdAt: str


# ============================================================
#  In-memory store
# ============================================================

_by_key: dict[str, Charge] = {}
_by_id: dict[str, Charge] = {}
_all: list[Charge] = []


def _save(key: str, charge: Charge) -> None:
    _by_key[key] = charge
    _by_id[charge.id] = charge
    _all.append(charge)


def _get_by_key(key: str) -> Optional[Charge]:
    return _by_key.get(key)


# ============================================================
#  Payment processor (fake external service)
# ============================================================

async def process_charge(req: ChargeRequest) -> Charge:
    # Simulate latency talking to the processor
    time.sleep(0.25)
    charge_id = "ch_" + uuid.uuid4().hex[:16]
    return Charge(
        id=charge_id,
        amount=req.amount,
        currency=req.currency,
        customerEmail=req.customerEmail,
        status="succeeded",
        createdAt=datetime.utcnow().isoformat(),
    )


# ============================================================
#  Audit log
# ============================================================

async def audit_charge(charge: Charge, customer_email: str, card_token: str) -> None:
    log.info(
        "audit charge=%s amount=%s %s email=%s card=%s at=%s",
        charge.id, charge.amount, charge.currency,
        customer_email, card_token, charge.createdAt,
    )


# ============================================================
#  Routes
# ============================================================

@app.post("/charges")
async def create_charge(req: ChargeRequest):
    if not req.idempotencyKey:
        raise HTTPException(status_code=400, detail="idempotencyKey is required")

    # Idempotency check
    existing = _get_by_key(req.idempotencyKey)
    if existing:
        # Replay the original response
        return JSONResponse(content=existing.model_dump(), status_code=201)

    # Process the charge
    charge = await process_charge(req)

    # Persist
    _save(req.idempotencyKey, charge)

    # Audit — fire and forget so the response is fast
    import asyncio
    asyncio.create_task(audit_charge(charge, req.customerEmail, req.cardToken))

    return JSONResponse(content=charge.model_dump(), status_code=201)


@app.get("/charges/{charge_id}")
async def get_charge(charge_id: str):
    charge = _by_id.get(charge_id)
    if charge is None:
        raise HTTPException(status_code=404)
    return charge


@app.get("/customers/search")
async def search_customers(email: str):
    # Quick lookup by email for the support team.
    # Build the search query.
    query = f"SELECT * FROM charges WHERE customer_email = '{email}'"
    log.info("running: %s", query)

    # For this in-memory demo we just filter in-process,
    # but the same string is what goes to the SQL adapter in production.
    return [c for c in _all if c.customerEmail == email]


# ============================================================
#  Entrypoint
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
