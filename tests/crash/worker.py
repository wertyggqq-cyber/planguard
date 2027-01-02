"""Isolated child process for injection and recovery phases."""
from __future__ import annotations
import argparse, importlib, json, sys
from pathlib import Path

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--adapter",required=True); p.add_argument("--phase",choices=("inject","recover"),required=True)
    p.add_argument("--fixture",required=True); p.add_argument("--workspace",required=True)
    a=p.parse_args(argv)
    from tests.crash.catalog import get_fixture
    adapter=importlib.import_module(a.adapter); fixture=get_fixture(a.fixture); workspace=Path(a.workspace)
    if a.phase=="inject":
        adapter.inject(fixture,workspace)
        print(f"fault point {fixture.fault_point!r} was not reached",file=sys.stderr)
        return 3
    result=adapter.recover(fixture,workspace)
    if not isinstance(result,dict): raise TypeError("adapter.recover must return a dict")
    print(json.dumps(result,sort_keys=True))
    return 0

if __name__=="__main__": raise SystemExit(main())
