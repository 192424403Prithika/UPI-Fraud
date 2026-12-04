"""Adapter stubs for connecting real authorized bank/PSP webhooks or Kafka streams.

DATA GOVERNANCE & COMPLIANCE:
Any production UPI source must be explicitly authorized, comply with NPCI/RBI
data-residency and audit rules, and de-identify customer VPAs/phone numbers
into irreversible HMAC tokens before reaching persistence.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.schemas import TransactionIngestItem


class BankWebhookAdapter:
    """Normalizes an authorized PSP/bank JSON webhook payload into TransactionIngestItem."""

    @staticmethod
    def adapt(payload: dict[str, Any]) -> TransactionIngestItem:
        return TransactionIngestItem(
            transaction_id=str(payload["txn_id"]),
            # Raw VPA or account ref is immediately HMAC-hashed inside IngestService
            user_ref=str(payload["payer_token"]),
            timestamp=datetime.fromisoformat(str(payload["txn_time"])).astimezone(UTC),
            amount=float(payload["amount_inr"]),
            lat=float(payload["geo_lat"]) if payload.get("geo_lat") is not None else None,
            lon=float(payload["geo_lon"]) if payload.get("geo_lon") is not None else None,
            region=str(payload.get("region", "Unknown")),
            source="api",
        )


class KafkaConsumerAdapterStub:
    """Reference stub showing how an aiokafka consumer feeds IngestService.enqueue_transaction.

    In production:
        async for msg in consumer:
            item = BankWebhookAdapter.adapt(json.loads(msg.value))
            await ingest_service.enqueue_transaction(item)
    """

    def __init__(self, topic: str = "upi.transactions.deidentified", bootstrap_servers: str = "kafka:9092") -> None:
        self.topic = topic
        self.bootstrap_servers = bootstrap_servers
