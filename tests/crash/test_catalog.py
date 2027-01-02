from __future__ import annotations
import pytest
from tests.crash.catalog import CATALOG, EXPECTED_COUNTS, get_fixture, validate_catalog

def test_catalog_is_complete_and_consistent():
    assert validate_catalog()==[]
    assert len(CATALOG)==56

def test_fixture_ids_are_unique():
    ids=[f.id for f in CATALOG]
    assert len(ids)==len(set(ids))

@pytest.mark.parametrize("group,count",EXPECTED_COUNTS.items())
def test_group_counts(group,count):
    assert sum(f.group==group for f in CATALOG)==count

def test_snapshot_staging_precedes_prepared():
    for fixture_id in ("SN0","SN1","SN2","SN3"):
        f=get_fixture(fixture_id)
        assert f.crash.journal=="absent"
        assert f.crash.manifest==f.crash.checkpoint=="G"
        assert f.recovered.manifest==f.recovered.checkpoint=="G"

def test_prepared_current_compensates_exactly_once():
    for f in CATALOG:
        if f.classification=="PREPARED_CURRENT" and f.status=="ok":
            assert f.generation_after==f.generation_before+2
            assert f.recovered.manifest==f.recovered.checkpoint=="G+2"

def test_external_plan_conflicts_are_never_overwritten():
    for fixture_id in ("R4","C1","C2","C3"):
        f=get_fixture(fixture_id)
        assert f.crash.plan==f.recovered.plan=="E"
        assert f.status=="blocked"

def test_bootstrap_success_only_after_complete_marker():
    for fixture_id in ("B0","B0a","B0b","B1","B2","B3","B3u","B3a"):
        f=get_fixture(fixture_id)
        assert f.recovered.install=="COMPLETE"
        assert f.recovered.manifest==f.recovered.checkpoint=="1"

def test_blocked_fixtures_remain_blocked():
    for f in CATALOG:
        if f.status=="blocked":
            assert f.recovered.blocked=="present"

def test_scenario_counts_match_declared_total():
    assert sum(EXPECTED_COUNTS.values())==56
