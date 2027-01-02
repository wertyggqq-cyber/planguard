"""Strict comparison of actual adapter observations to the fixture oracle."""
from __future__ import annotations
from typing import Any, Mapping
from tests.crash.catalog import DiskState, Fixture, generation

FIELDS=("plan","pending","journal","snapshots","blocked","temp","durability",
        "install","temp_key","permanent_key","fingerprint","marker_hmac")

def assert_state(fixture: Fixture, observed: Mapping[str,Any], *, phase: str) -> None:
    if phase not in {"crash","recovered"}: raise ValueError(f"invalid phase: {phase}")
    expected: DiskState = fixture.crash if phase=="crash" else fixture.recovered
    for name in FIELDS:
        want=getattr(expected,name); got=observed.get(name)
        if name=="temp": want,got=set(want),set(got or ())
        if want!=got: raise AssertionError(f"{fixture.id}/{phase}: {name} expected {want!r}, got {got!r}")
    for name in ("manifest","checkpoint"):
        want=generation(getattr(expected,name),fixture.generation_before)
        got=observed.get(f"{name}_generation")
        if want!=got: raise AssertionError(f"{fixture.id}/{phase}: {name} generation expected {want!r}, got {got!r}")

def assert_invariants(fixture: Fixture, crash: Mapping[str,Any],
                      final: Mapping[str,Any], result: Mapping[str,Any]) -> None:
    if result.get("status")!=fixture.status:
        raise AssertionError(f"{fixture.id}: expected status {fixture.status}, got {result.get('status')}")
    if fixture.status=="blocked":
        if final.get("blocked")!="present": raise AssertionError(f"{fixture.id}: block marker not persisted")
        if final.get("plan")!=fixture.recovered.plan: raise AssertionError(f"{fixture.id}: blocked recovery changed PLAN")
        return
    if fixture.status=="rejected":
        if final.get("plan")!=fixture.recovered.plan: raise AssertionError(f"{fixture.id}: rejected operation changed PLAN")
        if final.get("blocked")!=fixture.recovered.blocked: raise AssertionError(f"{fixture.id}: rejected operation changed block state")
        return
    mg=final.get("manifest_generation"); cg=final.get("checkpoint_generation")
    # M1: no rollback; PREPARED_PREVIOUS may legitimately remain at G.
    for name,value in (("manifest",mg),("checkpoint",cg)):
        if value is not None and value<fixture.generation_before:
            raise AssertionError(f"{fixture.id}: M1 {name} rollback: {value} < {fixture.generation_before}")
    # M2: exact transition.
    if fixture.generation_after is not None and (mg!=fixture.generation_after or cg!=fixture.generation_after):
        raise AssertionError(f"{fixture.id}: M2 expected {fixture.generation_after}, got manifest={mg}, checkpoint={cg}")
    # L: logical plan and authenticated references are separate checks.
    if final.get("plan")!=fixture.recovered.plan:
        raise AssertionError(f"{fixture.id}: L PLAN mismatch")
    if mg is not None and cg is not None and mg!=cg:
        raise AssertionError(f"{fixture.id}: L manifest/checkpoint mismatch")
    if final.get("manifest_hash_matches_checkpoint") is not True:
        raise AssertionError(f"{fixture.id}: L manifest digest not authenticated by checkpoint")
    if final.get("active_snapshot_refs_valid") is not True:
        raise AssertionError(f"{fixture.id}: L active snapshot references invalid")
    if final.get("last_commit_consistent") is not True:
        raise AssertionError(f"{fixture.id}: L last_commit inconsistent")
