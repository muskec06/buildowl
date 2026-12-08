"""Event names published by contract (listed in MANIFEST.publishes).

Payloads carry ids and amounts as strings (Decimal), never floats.
"""

CONTRACT_CREATED = "contract.created"  # {contract_id}
CLAIM_RECORDED = "claim.recorded"  # {contract_id, claim_id, period_end, gross, payable}
