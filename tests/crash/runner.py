"""Adapter-based subprocess runner; refuses to fake product crash coverage."""
from __future__ import annotations
import argparse, importlib, json, os, secrets, subprocess, sys, tempfile
from pathlib import Path
from tests.crash.catalog import CATALOG, Fixture, get_fixture, validate_catalog
from tests.crash.verify import assert_state, assert_invariants

def load_adapter(name):
    try: mod=importlib.import_module(name)
    except ImportError as exc:
        raise RuntimeError(f"Crash adapter {name!r} is unavailable; production transaction integration is required.") from exc
    missing=[n for n in ("setup","inspect") if not callable(getattr(mod,n,None))]
    if missing: raise RuntimeError(f"Crash adapter is missing: {', '.join(missing)}")
    return mod

def command(adapter,phase,fixture,workspace):
    return [sys.executable,"-m","tests.crash.worker","--adapter",adapter,"--phase",phase,
            "--fixture",fixture.id,"--workspace",str(workspace)]

def child(adapter,phase,fixture,workspace,token,timeout):
    env=os.environ.copy()
    env.update({"PLANGUARD_TEST_MODE":"1","PLANGUARD_TEST_TOKEN":token,
                "PLANGUARD_FAULT_AT":fixture.fault_point if phase=="inject" else "",
                "PLANGUARD_CRASH_EXIT_CODE":"86","PYTHONUNBUFFERED":"1"})
    return subprocess.run(command(adapter,phase,fixture,workspace),cwd=Path(__file__).resolve().parents[2],
                          env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=False)

def run_fixture(fixture: Fixture, adapter_name: str, root: Path, timeout: int=60):
    adapter=load_adapter(adapter_name); workspace=root/fixture.id; workspace.mkdir(parents=True,exist_ok=False)
    token=secrets.token_urlsafe(32); adapter.setup(fixture,workspace)
    crashed=child(adapter_name,"inject",fixture,workspace,token,timeout)
    if crashed.returncode!=86:
        raise AssertionError(f"{fixture.id}: expected os._exit(86), got {crashed.returncode}; "
                             f"stderr={crashed.stderr.decode(errors='replace')}")
    crash_state=adapter.inspect(fixture,workspace,phase="crash")
    assert_state(fixture,crash_state,phase="crash")
    recovered=child(adapter_name,"recover",fixture,workspace,token,timeout)
    if recovered.returncode!=0:
        raise AssertionError(f"{fixture.id}: recovery rc={recovered.returncode}; "
                             f"stderr={recovered.stderr.decode(errors='replace')}")
    try: result=json.loads(recovered.stdout.decode("utf-8"))
    except (UnicodeDecodeError,json.JSONDecodeError) as exc: raise AssertionError(f"{fixture.id}: invalid recovery JSON") from exc
    if result.get("status")!=fixture.status: raise AssertionError(f"{fixture.id}: wrong recovery status {result.get('status')}")
    final=adapter.inspect(fixture,workspace,phase="recovered")
    assert_state(fixture,final,phase="recovered")
    assert_invariants(fixture,crash_state,final,result)

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--list",action="store_true"); p.add_argument("--validate-catalog",action="store_true")
    p.add_argument("--fixture",action="append",default=[]); p.add_argument("--group")
    p.add_argument("--adapter",default="planguard.testing.crash_adapter")
    p.add_argument("--timeout",type=int,default=60); p.add_argument("--work-dir",type=Path)
    return p

def main(argv=None):
    a=parser().parse_args(argv)
    if a.list:
        for f in CATALOG: print(f"{f.id}\t{f.group}\t{f.fault_point}")
        return 0
    if a.validate_catalog:
        errors=validate_catalog()
        if errors: print("\n".join(errors),file=sys.stderr); return 1
        print(f"catalog valid: {len(CATALOG)} unique fixtures"); return 0
    chosen=list(CATALOG)
    if a.fixture:
        unknown=set(a.fixture)-{f.id for f in CATALOG}
        if unknown: print(f"unknown fixture IDs: {', '.join(sorted(unknown))}",file=sys.stderr); return 2
        chosen=[f for f in chosen if f.id in set(a.fixture)]
    if a.group: chosen=[f for f in chosen if f.group==a.group]
    if not chosen: print("no fixtures selected",file=sys.stderr); return 2
    if a.work_dir: a.work_dir.mkdir(parents=True,exist_ok=True); root=a.work_dir; manager=None
    else: manager=tempfile.TemporaryDirectory(prefix="planguard-crash-"); root=Path(manager.name)
    failures=[]
    try:
        for f in chosen:
            try: run_fixture(f,a.adapter,root,a.timeout); print(f"PASS {f.id}")
            except Exception as exc: failures.append((f.id,str(exc))); print(f"FAIL {f.id}: {exc}",file=sys.stderr)
    finally:
        if manager is not None: manager.cleanup()
    if failures: print(f"{len(failures)}/{len(chosen)} failed",file=sys.stderr); return 1
    print(f"{len(chosen)} fixtures passed"); return 0

if __name__=="__main__": raise SystemExit(main())
