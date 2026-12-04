"""API, RBAC, WebSocket, Online Update, and Simulator integration tests."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    """Create isolated SQLite DB and TestClient with lifespan startup."""
    db_file = tmp_path_factory.mktemp("db") / "test_fraudwatch.db"
    settings = get_settings()
    original_db = settings.DATABASE_URL
    settings.DATABASE_URL = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    # Rebind db engine for isolated test database
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    import app.db as db_mod

    db_mod.engine = db_mod.create_engine_from_url(settings.DATABASE_URL)
    db_mod.AsyncSessionLocal = async_sessionmaker(
        bind=db_mod.engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    import app.core.online_update as ou_mod
    import app.main as main_mod
    import app.seed.generate_training_data as seed_mod
    import app.services.ingest as ingest_mod

    seed_mod.AsyncSessionLocal = db_mod.AsyncSessionLocal
    ingest_mod.AsyncSessionLocal = db_mod.AsyncSessionLocal
    main_mod.AsyncSessionLocal = db_mod.AsyncSessionLocal
    _ = ou_mod

    app = create_app()
    with TestClient(app) as c:
        yield c

    settings.DATABASE_URL = original_db


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_auth_roles_and_ingest_api_key_enforcement(client: TestClient) -> None:
    settings = get_settings()
    viewer_tok = _login(client, "viewer@fraudwatch.local", "ViewerPass123!")
    analyst_tok = _login(client, "analyst@fraudwatch.local", "AnalystPass123!")
    admin_tok = _login(client, settings.DEFAULT_ADMIN_EMAIL, settings.DEFAULT_ADMIN_PASSWORD)

    # Missing X-API-Key rejected
    r_no_key = client.post(
        "/api/v1/transactions/ingest",
        json={
            "transaction_id": "TXN-NO-KEY",
            "user_ref": "u1",
            "timestamp": datetime.now(UTC).isoformat(),
            "amount": 500.0,
        },
    )
    assert r_no_key.status_code == 401

    # Viewer cannot update thresholds (admin only) or start simulator (analyst+)
    r_viewer_sim = client.post(
        "/api/v1/simulator/start",
        headers={"Authorization": f"Bearer {viewer_tok}"},
    )
    assert r_viewer_sim.status_code == 403

    r_analyst_thr = client.put(
        "/api/v1/model/thresholds",
        headers={"Authorization": f"Bearer {analyst_tok}"},
        json={"suspicious_threshold": 12.0, "fraudulent_threshold": 35.0, "binary_threshold": 0.3},
    )
    assert r_analyst_thr.status_code == 403

    r_admin_thr = client.put(
        "/api/v1/model/thresholds",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"suspicious_threshold": 10.0, "fraudulent_threshold": 30.0, "binary_threshold": 0.3},
    )
    assert r_admin_thr.status_code == 200


def test_ingest_score_alert_duplicate_and_online_label_update(client: TestClient) -> None:
    settings = get_settings()
    analyst_tok = _login(client, "analyst@fraudwatch.local", "AnalystPass123!")
    headers_api = {"X-API-Key": settings.INGEST_API_KEY}
    headers_analyst = {"Authorization": f"Bearer {analyst_tok}"}

    # High-risk night + high-amount + impossible-travel transaction
    ts = datetime(2025, 4, 1, 2, 15, tzinfo=UTC).isoformat()
    payload = {
        "transaction_id": "TXN-HIGH-RISK-001",
        "user_ref": "user_alice_99",
        "timestamp": ts,
        "amount": 25000.0,
        "lat": 28.6139,
        "lon": 77.2090,
        "region": "Delhi",
        "speed_kmph": 1400.0,
    }
    resp = client.post("/api/v1/transactions/ingest", json=payload, headers=headers_api)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["accepted"] == 1
    item = data["results"][0]
    assert item["transaction"]["risk_class"] == "Potentially Fraudulent"
    assert item["transaction"]["risk_score"] >= 30.0
    assert item["transaction"]["latency_ms"] < 50.0
    assert item["alert_id"] is not None

    # Duplicate rejected with 409
    dup_resp = client.post("/api/v1/transactions/ingest", json=payload, headers=headers_api)
    assert dup_resp.status_code == 409

    # Check counts before online label update
    before_params = client.get("/api/v1/model/params", headers=headers_analyst).json()
    before_fraud_total = before_params["class_totals"]["fraud"]

    # Review alert as confirmed_fraud -> triggers online count update
    alert_id = item["alert_id"]
    rev_resp = client.patch(
        f"/api/v1/alerts/{alert_id}",
        json={"status": "confirmed_fraud", "notes": "Verified impossible travel fraud"},
        headers=headers_analyst,
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["status"] == "confirmed_fraud"

    after_params = client.get("/api/v1/model/params", headers=headers_analyst).json()
    assert after_params["class_totals"]["fraud"] == before_fraud_total + 1


def test_websocket_receives_transaction_scored_within_one_second(client: TestClient) -> None:
    settings = get_settings()
    analyst_tok = _login(client, "analyst@fraudwatch.local", "AnalystPass123!")

    with client.websocket_connect(f"/ws/live?token={analyst_tok}") as ws:
        t0 = time.perf_counter()
        resp = client.post(
            "/api/v1/transactions/ingest",
            headers={"X-API-Key": settings.INGEST_API_KEY},
            json={
                "transaction_id": "TXN-WS-TEST-001",
                "user_ref": "ws_user_1",
                "timestamp": datetime(2025, 4, 1, 14, 0, tzinfo=UTC).isoformat(),
                "amount": 450.0,
                "speed_kmph": 25.0,
            },
        )
        assert resp.status_code == 200
        msg = ws.receive_json()
        elapsed = time.perf_counter() - t0
        assert msg["type"] == "transaction_scored"
        assert msg["data"]["transaction"]["external_txn_id"] == "TXN-WS-TEST-001"
        assert elapsed < 1.0


def test_simulator_at_50_tps_and_explain_endpoint(client: TestClient) -> None:
    analyst_tok = _login(client, "analyst@fraudwatch.local", "AnalystPass123!")
    headers = {"Authorization": f"Bearer {analyst_tok}"}

    # Explain what-if endpoint
    exp = client.post(
        "/api/v1/model/explain",
        headers=headers,
        json={"hour": 2, "amount_inr": 15000.0, "speed_kmph": 1200.0},
    )
    assert exp.status_code == 200
    exp_json = exp.json()
    assert exp_json["risk_class"] == "Potentially Fraudulent"
    assert exp_json["p_joint"] > exp_json["p_time"]

    # Configure simulator at 50 tps and run briefly
    cfg = client.put(
        "/api/v1/simulator/config",
        headers=headers,
        json={"rate_per_sec": 50.0, "fraud_injection_rate": 0.05},
    )
    assert cfg.status_code == 200

    st_start = client.post("/api/v1/simulator/start", headers=headers)
    assert st_start.status_code == 200
    assert st_start.json()["running"] is True

    time.sleep(1.2)
    st_mid = client.get("/api/v1/simulator/status", headers=headers).json()
    assert st_mid["emitted_count"] >= 20

    st_stop = client.post("/api/v1/simulator/stop", headers=headers)
    assert st_stop.status_code == 200
    assert st_stop.json()["running"] is False
