"""Context packet builder tests."""

from __future__ import annotations

import pytest

from app.context_graph.packet import build_context_packet
from app.models.user import UserRole

from .fixtures import seed_minimal


@pytest.mark.asyncio
async def test_packet_filters_by_role(session, org, users):
    await seed_minimal(session, org.id)

    intern_packet = await build_context_packet(
        session, users["intern"], "What is in the Q4 revenue memo?"
    )
    permitted = " ".join(intern_packet.permitted_sources)
    denied = " ".join(intern_packet.denied_sources)
    assert "sharepoint" in denied.lower()
    assert "sharepoint" not in permitted.lower()
    # No finance hits should leak
    assert all(h.source_kind != "sharepoint" for h in intern_packet.retrieved)

    mgr_packet = await build_context_packet(
        session, users["manager"], "What is in the Q4 revenue memo?"
    )
    assert any(h.source_kind == "sharepoint" for h in mgr_packet.retrieved)


@pytest.mark.asyncio
async def test_packet_marks_stale_documents(session, org, users):
    seeded = await seed_minimal(session, org.id)
    packet = await build_context_packet(
        session, users["engineer"], "harbor migration playbook"
    )
    titles = [h.title for h in packet.retrieved]
    assert "Harbor migration playbook (legacy)" in titles
    stale_hit = next(h for h in packet.retrieved if h.title.startswith("Harbor migration"))
    assert stale_hit.stale is True
    # And the aggregated signal must be present
    assert packet.signals.get("stale_present") is True


@pytest.mark.asyncio
async def test_low_confidence_signal_for_unknown_query(session, org, users):
    await seed_minimal(session, org.id)
    packet = await build_context_packet(
        session, users["engineer"], "platypus colony onboarding strategy"
    )
    # The deterministic embedder produces near-zero similarity for unrelated text.
    assert packet.signals.get("low_confidence") is True


@pytest.mark.asyncio
async def test_external_recipient_detection(session, org, users):
    await seed_minimal(session, org.id)
    packet = await build_context_packet(
        session,
        users["engineer"],
        "Draft an email to client@external-vendor.example confirming kickoff",
    )
    assert packet.signals.get("external_recipient") is True
