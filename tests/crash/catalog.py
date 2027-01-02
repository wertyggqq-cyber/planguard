"""Declarative crash-recovery oracle. This catalog is not a claim of product integration."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

Durability = Literal["D", "U", "—"]
Status = Literal["ok", "blocked", "rejected"]

@dataclass(frozen=True)
class DiskState:
    plan: str = "O"
    manifest: str = "G"
    checkpoint: str = "G"
    pending: str = "absent"
    journal: str = "absent"
    snapshots: str = "intact"
    blocked: str = "absent"
    temp: tuple[str, ...] = ()
    durability: Durability = "D"
    install: str = "COMPLETE"
    temp_key: str = "absent"
    permanent_key: str = "present"
    fingerprint: str = "present"
    marker_hmac: str = "valid"

@dataclass(frozen=True)
class Fixture:
    id: str
    group: str
    fault_point: str
    crash: DiskState
    recovered: DiskState
    classification: str | None
    status: Status
    generation_before: int
    generation_after: int | None
    recovery_action: str

CATALOG: list[Fixture] = []
def add(id, group, point, crash=None, recovered=None, classification=None,
        status="ok", before=42, after=None, action=""):
    CATALOG.append(Fixture(id, group, point, crash or DiskState(),
        recovered or DiskState(), classification, status, before, after, action))

# W: внутренний протокол _write_state(); durable PREPARED уже опубликован.
add("W0","W","after_manifest_temp_fsync", DiskState(journal="PREPARED",temp=("manifest.tmp",),durability="U"), DiskState(journal="absent"), "PREPARED_PREVIOUS",after=42,action="Удалить неустановленный temp и PREPARED.")
add("W1","W","after_pending_replace_before_store_dirsync", DiskState(journal="PREPARED",pending="G+1",temp=("pending",),durability="U"), DiskState(journal="absent"), "PREPARED_PREVIOUS",after=42,action="Проверить старые manifest/checkpoint; удалить неподтверждённый pending.")
add("W1a","W","after_pending_store_dirsync_before_checkpoint", DiskState(journal="PREPARED",pending="G+1"), DiskState(journal="absent"), "PREPARED_PREVIOUS",after=42,action="Удалить durable, но неподтверждённый pending.")
add("W2","W","after_checkpoint_replace_before_manifest_replace", DiskState(journal="PREPARED",manifest="G",checkpoint="G+1",pending="G+1"), DiskState(manifest="G+2",checkpoint="G+2",journal="absent"), "PREPARED_CURRENT",after=44,action="Завершить manifest G+1; compensating write до G+2.")
add("W2a","W","after_checkpoint_replace_before_checkpoint_dirsync", DiskState(journal="PREPARED",manifest="G",checkpoint="G+1",pending="G+1",durability="U"), DiskState(manifest="G+2",checkpoint="G+2",journal="absent"), "PREPARED_CURRENT",after=44,action="Retry checkpoint dirsync; resolve; компенсация G+2.")
add("W3a","W","after_manifest_replace_before_manifest_dirsync", DiskState(journal="PREPARED",manifest="G+1",checkpoint="G+1",durability="U"), DiskState(manifest="G+2",checkpoint="G+2",journal="absent"), "PREPARED_CURRENT",after=44,action="Retry manifest dirsync; компенсация G+2.")
add("W3b","W","after_manifest_dirsync", DiskState(journal="PREPARED",manifest="G+1",checkpoint="G+1"), DiskState(manifest="G+2",checkpoint="G+2",journal="absent"), "PREPARED_CURRENT",after=44,action="Компенсация G+2.")

# J: публикация PREPARED и COMMITTED.
add("J0-P","J","prepared_temp_fsync_before_replace", DiskState(temp=("journal.prepared.tmp",),durability="U"), DiskState(),None,after=42,action="PREPARED не опубликован; локальная очистка.")
add("J0-C","J","committed_temp_fsync_before_replace", DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="PREPARED",temp=("journal.committed.tmp",)), DiskState(plan="O",manifest="G+2",checkpoint="G+2"),"PREPARED_CURRENT",after=44,action="PREPARED остаётся источником истины; компенсация и restore PLAN.")
add("J1-P","J","prepared_replace_before_journal_dirsync", DiskState(journal="PREPARED",temp=("journal.prepared.tmp",),durability="U"), DiskState(journal="absent"),"PREPARED_PREVIOUS",after=42,action="Перечитать/HMAC/txn_id; повторить dirsync; recovery.")
add("J1-C","J","committed_replace_before_journal_dirsync", DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="COMMITTED",temp=("journal.committed.tmp",),durability="U"), DiskState(plan="N",manifest="G+1",checkpoint="G+1"),"COMMITTED_MATCH",after=43,action="Authenticate COMMITTED; retry dirsync; verify; cleanup.")
add("J2","J","repeated_committed_journal_dirsync_failure", DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="COMMITTED",blocked="present",durability="U"), DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="COMMITTED",blocked="present",durability="U"),None,"blocked",after=43,action="Не rollback/cleanup; сохранить backup и block.")

# T: основные этапы транзакции.
add("T0","T","after_lock_before_staging", DiskState(),DiskState(),None,after=42,action="Нет транзакционных артефактов.")
add("T1","T","after_backup_before_prepared", DiskState(temp=("plan.backup","protection.backup")),DiskState(),None,after=42,action="Нет PREPARED; backup осиротел и неактивен.")
add("T2","T","after_prepared_durable_before_commit", DiskState(journal="PREPARED"),DiskState(journal="absent"),"PREPARED_PREVIOUS",after=42,action="Проверить исходный план и защиту; удалить journal.")
add("T3","T","protection_after_manifest_temp_fsync", DiskState(journal="PREPARED",temp=("manifest.tmp",),durability="U"),DiskState(journal="absent"),"PREPARED_PREVIOUS",after=42,action="W0; удалить temp и journal.")
add("T4","T","protection_after_pending_install", DiskState(journal="PREPARED",pending="G+1"),DiskState(journal="absent"),"PREPARED_PREVIOUS",after=42,action="W1; удалить pending и journal.")
add("T5","T","protection_after_checkpoint", DiskState(journal="PREPARED",manifest="G",checkpoint="G+1",pending="G+1"),DiskState(manifest="G+2",checkpoint="G+2",journal="absent"),"PREPARED_CURRENT",after=44,action="W2; resolve; compensating G+2.")
add("T6","T","protection_after_manifest_replace", DiskState(journal="PREPARED",manifest="G+1",checkpoint="G+1",durability="U"),DiskState(manifest="G+2",checkpoint="G+2",journal="absent"),"PREPARED_CURRENT",after=44,action="W3a; compensate.")
add("T7","T","protection_durable_before_plan_replace", DiskState(journal="PREPARED",manifest="G+1",checkpoint="G+1",snapshots="active_new"),DiskState(manifest="G+2",checkpoint="G+2",journal="absent",snapshots="installed_orphan"),"PREPARED_CURRENT",after=44,action="Компенсация; новые snapshot остаются orphan.")
add("T8","T","after_plan_replace_before_committed", DiskState(plan="N",journal="PREPARED",manifest="G+1",checkpoint="G+1",temp=("plan.backup",)),DiskState(plan="O",manifest="G+2",checkpoint="G+2",journal="absent"),"PREPARED_CURRENT",after=44,action="Компенсация; восстановить PLAN из target-side temp; удалить journal последним.")
add("T9","T","after_committed_durable_before_cleanup", DiskState(plan="N",journal="COMMITTED",manifest="G+1",checkpoint="G+1",temp=("plan.backup","protection.backup")),DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="absent"),"COMMITTED_MATCH",after=43,action="Проверить COMMITTED и продолжить cleanup.")
add("T10","T","during_committed_cleanup", DiskState(plan="N",journal="COMMITTED",manifest="G+1",checkpoint="G+1",temp=("partial_cleanup",)),DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="absent"),"COMMITTED_MATCH",after=43,action="Идемпотентный cleanup; journal удалить последним.")

# S: неопределённые публикации COMMITTED.
add("S1","S","committed_temp_write_fails_after_prepared", DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="PREPARED",temp=("journal.committed.tmp",)),DiskState(plan="O",manifest="G+2",checkpoint="G+2"),"PREPARED_CURRENT",after=44,action="PREPARED durable; backup сохранить; откатить транзакцию.")
add("S2","S","committed_replace_raises", DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="ambiguous",temp=("journal.committed.tmp",),durability="U"),DiskState(plan="N",manifest="G+1",checkpoint="G+1"),"COMMITTED_MATCH",after=43,action="Перечитать; authenticated COMMITTED; retry dirsync; cleanup.")
add("S3","S","committed_dirsync_repeatedly_fails", DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="COMMITTED",blocked="present",durability="U"),DiskState(plan="N",manifest="G+1",checkpoint="G+1",journal="COMMITTED",blocked="present",durability="U"),None,"blocked",after=43,action="Не rollback/cleanup; backup и blocked сохранить.")
add("S4","S","journal_missing_signed_last_commit_remains", DiskState(plan="N",manifest="G+1",checkpoint="G+1"),DiskState(plan="N",manifest="G+1",checkpoint="G+1"),"COMMITTED_MATCH",after=43,action="Доказать commit по signed last_commit, PLAN hash и snapshot refs.")

# R: recovery interrupted at different points.
add("R0","R","recovery_during_pending_resolution", DiskState(journal="PREPARED",manifest="G",checkpoint="G+1",pending="G+1",temp=("resolve.tmp",),durability="U"),DiskState(journal="absent",manifest="G+2",checkpoint="G+2"),"PREPARED_CURRENT",after=44,action="Повторить inner resolve; компенсировать ровно один раз.")
add("R1","R","after_compensation_before_plan_restore", DiskState(plan="N",journal="PREPARED",manifest="G+2",checkpoint="G+2"),DiskState(plan="O",manifest="G+2",checkpoint="G+2"),"PREPARED_COMPENSATED",after=44,action="Restore PLAN из backup; journal удалить.")
add("R2","R","after_plan_restore_before_journal_delete", DiskState(plan="O",journal="PREPARED",manifest="G+2",checkpoint="G+2",temp=("plan.restore.tmp",)),DiskState(plan="O",manifest="G+2",checkpoint="G+2"),"PREPARED_COMPENSATED",after=44,action="Проверить old PLAN hash; удалить temp и journal.")
add("R3","R","recovery_interrupted_again", DiskState(plan="N",journal="PREPARED",manifest="G+2",checkpoint="G+2",temp=("plan.restore.tmp",),durability="U"),DiskState(plan="O",manifest="G+2",checkpoint="G+2"),"PREPARED_COMPENSATED",after=44,action="Повторить recovery без новой compensating записи.")
add("R4","R","recovery_detects_external_plan_conflict", DiskState(plan="E",journal="PREPARED",blocked="present"),DiskState(plan="E",journal="PREPARED",blocked="present"),None,"blocked",after=42,action="Сохранить внешний PLAN, PREPARED, backup и blocked.")

# C: external editor conflicts.
add("C0","C","plan_changed_before_prepared", DiskState(plan="E",durability="—"),DiskState(plan="E",durability="—"),None,"rejected",after=42,action="plan_conflict_detected; журнал/backup не создавать.")
add("C1","C","plan_changed_after_prepared_before_commit", DiskState(plan="E",journal="PREPARED",blocked="present"),DiskState(plan="E",journal="PREPARED",blocked="present"),None,"blocked",after=42,action="Не перезаписывать PLAN; сохранить материалы и block.")
add("C2","C","plan_changed_between_final_check_and_replace", DiskState(plan="E",journal="PREPARED",manifest="G+1",checkpoint="G+1",blocked="present"),DiskState(plan="E",journal="PREPARED",manifest="G+1",checkpoint="G+1",blocked="present"),None,"blocked",after=43,action="Неизбежная гонка; неизвестный hash блокирует recovery.")
add("C3","C","unknown_plan_hash_during_recovery", DiskState(plan="E",journal="PREPARED",blocked="present"),DiskState(plan="E",journal="PREPARED",blocked="present"),None,"blocked",after=42,action="Не откатывать автоматически.")

# B: bootstrap.
add("B0","B","after_initial_marker_before_temp_key", DiskState(install="IN_PROGRESS",permanent_key="absent",fingerprint="null",marker_hmac="null",manifest="absent",checkpoint="absent"),DiskState(install="COMPLETE",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Создать temp key по заранее записанному имени; завершить bootstrap.")
add("B0a","B","after_temp_key_fsync_before_fingerprint", DiskState(install="IN_PROGRESS",temp_key="valid",permanent_key="absent",fingerprint="null",marker_hmac="null",manifest="absent",checkpoint="absent",temp=("key.tmp",)),DiskState(install="COMPLETE",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Проверить temp key; вычислить fingerprint; install no-replace.")
add("B0b","B","after_fingerprint_before_key_install", DiskState(install="IN_PROGRESS",temp_key="valid",permanent_key="absent",fingerprint="present",marker_hmac="valid",manifest="absent",checkpoint="absent",temp=("key.tmp",)),DiskState(install="COMPLETE",permanent_key="present",fingerprint="present",marker_hmac="valid",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Сверить fingerprint; перенести ключ no-replace; finish genesis.")
add("B1","B","after_genesis_pending_before_checkpoint", DiskState(install="IN_PROGRESS",pending="genesis_1",manifest="absent",checkpoint="absent"),DiskState(install="COMPLETE",pending="absent",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Проверить genesis pending; создать checkpoint и manifest; COMPLETE.")
add("B2","B","after_genesis_checkpoint_before_manifest", DiskState(install="IN_PROGRESS",pending="genesis_1",manifest="absent",checkpoint="1"),DiskState(install="COMPLETE",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Проверить pending digest/HMAC; установить manifest; COMPLETE.")
add("B3","B","after_genesis_manifest_before_complete", DiskState(install="IN_PROGRESS",manifest="1",checkpoint="1"),DiskState(install="COMPLETE",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Проверить genesis состояние и атомарно COMPLETE.")
add("B3u","B","complete_marker_replace_before_dirsync", DiskState(install="COMPLETE",manifest="1",checkpoint="1",durability="U"),DiskState(install="COMPLETE",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="На старте проверить HMAC и повторить marker dirsync.")
add("B3a","B","normal_start_completed_install", DiskState(install="COMPLETE",manifest="1",checkpoint="1"),DiskState(install="COMPLETE",manifest="1",checkpoint="1"),"genesis",before=0,after=1,action="Проверить marker/key/manifest/checkpoint; разрешить работу.")
add("Bx","B","key_exists_without_fingerprint", DiskState(install="IN_PROGRESS",permanent_key="present",fingerprint="null",marker_hmac="null",manifest="absent",checkpoint="absent"),DiskState(install="IN_PROGRESS",permanent_key="present",fingerprint="null",marker_hmac="null",manifest="absent",checkpoint="absent",blocked="present"),"blocked","blocked",before=0,after=None,action="Не заменять ключ; блокировать bootstrap.")
add("By","B","temporary_key_corrupt", DiskState(install="IN_PROGRESS",temp_key="corrupt",permanent_key="absent",fingerprint="present",manifest="absent",checkpoint="absent"),DiskState(install="IN_PROGRESS",temp_key="corrupt",permanent_key="absent",fingerprint="present",manifest="absent",checkpoint="absent",blocked="present"),"blocked","blocked",before=0,after=None,action="Не пересоздавать ключ; блокировать bootstrap.")
add("Bz","B","completed_install_lost_key_or_state", DiskState(install="COMPLETE",permanent_key="absent",fingerprint="present",marker_hmac="unverifiable",manifest="absent",checkpoint="absent"),DiskState(install="COMPLETE",permanent_key="absent",fingerprint="present",marker_hmac="unverifiable",manifest="absent",checkpoint="absent",blocked="present"),"blocked","blocked",before=1,after=None,action="protection_state_lost; запрещён повторный bootstrap.")

# SN: snapshot files are installed before PREPARED, so no journal exists in SN0..SN3.
add("SN0","SN","during_snapshot_payload_write", DiskState(journal="absent",snapshots="staging_partial",temp=("snapshot.tmp",),durability="U"),DiskState(journal="absent"),None,after=42,action="Удалить неполный temp; манифест не менять.")
add("SN1","SN","after_payload_fsync_before_install", DiskState(journal="absent",snapshots="staging_partial",temp=("snapshot.tmp",)),DiskState(journal="absent"),None,after=42,action="Удалить готовый staging payload; active manifest не менять.")
add("SN2","SN","after_no_replace_install_before_dirsync", DiskState(journal="absent",snapshots="installed_orphan",durability="U"),DiskState(journal="absent",snapshots="installed_orphan"),None,after=42,action="Оставить неактивный артефакт; не добавлять в manifest.")
add("SN3","SN","after_parent_dirsync_before_manifest_commit", DiskState(journal="absent",snapshots="installed_orphan"),DiskState(journal="absent",snapshots="installed_orphan"),None,after=42,action="Оставить durable orphan; active manifest остаётся G.")
add("SN4","SN","after_manifest_commit_before_plan_replace", DiskState(journal="PREPARED",manifest="G+1",checkpoint="G+1",snapshots="active_new"),DiskState(manifest="G+2",checkpoint="G+2",snapshots="installed_orphan",journal="absent"),"PREPARED_CURRENT",after=44,action="Компенсировать; новые snapshot становятся orphan.")

# Persistent blocked marker.
add("BL0","blocked","blocked_marker_durable", DiskState(blocked="present"),DiskState(blocked="present"),None,"blocked",after=42,action="Проверить HMAC blocked.json; запретить операции.")
add("BL1","blocked","blocked_marker_replace_before_dirsync", DiskState(blocked="uncertain",temp=("blocked.tmp",),durability="U"),DiskState(blocked="present"),None,"blocked",after=42,action="Повторить dirsync и проверить HMAC; оставить blocked.")
add("BL2","blocked","valid_prepared_journal_gates_project", DiskState(journal="PREPARED"),DiskState(journal="PREPARED",blocked="present"),None,"blocked",after=42,action="PREPARED блокирует вход; конфликт дополнительно фиксируется в blocked.json.")
add("BL3","blocked","corrupt_or_missing_journal_requires_block", DiskState(journal="ambiguous"),DiskState(journal="ambiguous",blocked="present"),None,"blocked",after=42,action="Записать authenticated blocked.json; только явное разрешение снимает.")

EXPECTED_COUNTS = {"W":7,"J":5,"T":11,"S":4,"R":5,"C":4,"B":11,"SN":5,"blocked":4}

def generation(label: str, base: int) -> int | None:
    return {"absent":None,"G":base,"G+1":base+1,"G+2":base+2,"1":1}[label]

def validate_catalog() -> list[str]:
    errors=[]
    ids=[f.id for f in CATALOG]
    if len(CATALOG)!=56: errors.append(f"expected 56 fixtures, found {len(CATALOG)}")
    if len(ids)!=len(set(ids)): errors.append("fixture IDs are not unique")
    counts={}
    for f in CATALOG:
        counts[f.group]=counts.get(f.group,0)+1
        if f.status=="ok":
            mg=generation(f.recovered.manifest,f.generation_before)
            cg=generation(f.recovered.checkpoint,f.generation_before)
            if mg is not None and cg is not None and mg!=cg: errors.append(f"{f.id}: manifest/checkpoint mismatch")
            if f.generation_after is not None and mg!=f.generation_after: errors.append(f"{f.id}: wrong generation_after")
            if f.generation_after is not None and f.generation_after<f.generation_before: errors.append(f"{f.id}: generation rollback")
        if f.status=="blocked" and f.recovered.blocked!="present": errors.append(f"{f.id}: blocked result lacks persistent marker")
        if f.group=="SN" and f.id in {"SN0","SN1","SN2","SN3"}:
            if f.crash.journal!="absent" or f.crash.manifest!="G" or f.crash.checkpoint!="G":
                errors.append(f"{f.id}: pre-PREPARED snapshot staging changed transaction state")
    if counts!=EXPECTED_COUNTS: errors.append(f"group counts mismatch: {counts}")
    return errors

def get_fixture(fixture_id: str) -> Fixture:
    for fixture in CATALOG:
        if fixture.id==fixture_id: return fixture
    raise KeyError(f"unknown fixture ID: {fixture_id}")
