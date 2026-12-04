"""Live simulator control endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_current_user, require_roles
from app.models import User
from app.schemas import SimulatorConfigRequest
from app.services.simulator import SimulatorService

router = APIRouter(prefix="/simulator", tags=["simulator"])


def _get_sim(request: Request) -> SimulatorService:
    return request.app.state.simulator_service


@router.get("/status")
async def simulator_status(
    _user: User = Depends(get_current_user),
    sim: SimulatorService = Depends(_get_sim),
) -> dict[str, Any]:
    return sim.status()


@router.post("/start")
async def start_simulator(
    _user: User = Depends(require_roles("admin", "analyst")),
    sim: SimulatorService = Depends(_get_sim),
) -> dict[str, Any]:
    return await sim.start()


@router.post("/stop")
async def stop_simulator(
    _user: User = Depends(require_roles("admin", "analyst")),
    sim: SimulatorService = Depends(_get_sim),
) -> dict[str, Any]:
    return await sim.stop()


@router.put("/config")
async def configure_simulator(
    body: SimulatorConfigRequest,
    _user: User = Depends(require_roles("admin", "analyst")),
    sim: SimulatorService = Depends(_get_sim),
) -> dict[str, Any]:
    return sim.configure(body.rate_per_sec, body.fraud_injection_rate)
