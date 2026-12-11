"""Bounded synthetic UTXO accounting for S2-R0. No chain parsing or network."""
import argparse
from collections import Counter
import ctypes as ct
import json
from pathlib import Path
import sys
import time

from .contracts import document


def windows_job(limits):
    if sys.platform != "win32":
        raise RuntimeError("R0 measured prototype requires the Windows Job Object limit")
    from ctypes import wintypes as wt

    class Basic(ct.Structure):
        _fields_ = [("user_time",ct.c_longlong),("job_user_time",ct.c_longlong),("flags",wt.DWORD),
                    ("min_ws",ct.c_size_t),("max_ws",ct.c_size_t),("processes",wt.DWORD),
                    ("affinity",ct.c_size_t),("priority",wt.DWORD),("scheduling",wt.DWORD)]

    class Extended(ct.Structure):
        _fields_ = [("basic",Basic),("io_counters",ct.c_ulonglong * 6),
                    ("process_memory",ct.c_size_t),("job_memory",ct.c_size_t),
                    ("peak_process_memory",ct.c_size_t),("peak_job_memory",ct.c_size_t)]

    kernel = ct.WinDLL("kernel32",use_last_error=True)
    kernel.CreateJobObjectW.argtypes = (ct.c_void_p,wt.LPCWSTR)
    kernel.CreateJobObjectW.restype = wt.HANDLE
    kernel.GetCurrentProcess.restype = wt.HANDLE
    kernel.SetInformationJobObject.argtypes = (wt.HANDLE,ct.c_int,ct.c_void_p,wt.DWORD)
    kernel.AssignProcessToJobObject.argtypes = (wt.HANDLE,wt.HANDLE)
    kernel.QueryInformationJobObject.argtypes = (wt.HANDLE,ct.c_int,ct.c_void_p,wt.DWORD,ct.c_void_p)
    job = kernel.CreateJobObjectW(None,None)
    info = Extended()
    # user-mode process CPU + process commit memory + one active process
    info.basic.flags = 0x2 | 0x8 | 0x100
    info.basic.user_time = limits["cpu_seconds"] * 10_000_000
    info.basic.processes = 1
    info.process_memory = limits["process_committed_bytes"]
    if not job or not kernel.SetInformationJobObject(job,9,ct.byref(info),ct.sizeof(info)):
        raise ct.WinError(ct.get_last_error())
    if not kernel.AssignProcessToJobObject(job,kernel.GetCurrentProcess()):
        raise ct.WinError(ct.get_last_error())

    def measurement():
        current = Extended()
        if not kernel.QueryInformationJobObject(job,9,ct.byref(current),ct.sizeof(current),None):
            raise ct.WinError(ct.get_last_error())
        if current.basic.flags != info.basic.flags or current.process_memory != info.process_memory:
            raise RuntimeError("job limits changed")
        return current.peak_process_memory

    return measurement


def observable(record, cutoff):
    return max(record["clocks"]) <= cutoff


def visible_price(versions, cutoff):
    eligible = [v for v in versions if observable(v,cutoff)]
    return eligible[-1]["cents"] if eligible else None


def full_state(seed, prefix):
    """Recompute from creation events less all spent IDs in this tiny unique-ID fixture."""
    key,sat,day,height,coinbase = seed["coin"]
    emitted = {key:(sat,day,height,coinbase)}
    spent = set()
    for b in prefix:
        for key,sat,spendable in b["coinbase"]:
            if spendable:
                emitted[key] = (sat,b["day"],b["height"],True)
        for tx in b["transactions"]:
            spent.update(tx["inputs"])
            for key,sat,spendable in tx["outputs"]:
                if spendable:
                    emitted[key] = (sat,b["day"],b["height"],False)
    return {key:coin for key,coin in emitted.items() if key not in spent}


def insert_outputs(block, outputs, coinbase, coins, delta, undo):
    for key,sats,spendable in outputs:
        if sats < 0 or key in coins:
            raise ValueError("negative quantity or duplicate live outpoint")
        if spendable:
            coins[key] = (sats,block["day"],block["height"],coinbase)
            delta[block["day"]] += sats
            undo.append((key,None))


class Ledger:
    def __init__(self,seed):
        self.seed = seed
        self.coins = full_state(seed,[])
        self.cohorts = Counter({c[1]:c[0] for c in self.coins.values()})
        self.height = seed["height"]
        self.tip = seed["tip"]
        self.undo = []
        self.blocks = {}

    def add(self,b):
        seen = self.blocks.get(b["id"])
        if seen is not None and seen!=b:
            raise ValueError("duplicate block identifier with changed bytes")
        if seen is not None and any(b["id"]==r[0]["id"] for r in self.undo):
            return "replay"
        if b["prev"]!=self.tip or b["height"]!=self.height+1:
            raise ValueError("nonparent block")
        coins = self.coins.copy()
        delta = Counter()
        undo = []
        burns = fees = 0
        for tx in b["transactions"]:
            if len(tx["inputs"]) != len(set(tx["inputs"])):
                raise ValueError("duplicate input")
            input_sats = 0
            for key in tx["inputs"]:
                if key not in coins:
                    raise ValueError("missing prevout")
                coin = coins[key]
                if coin[3] and b["height"]-coin[2] < 100:
                    raise ValueError("immature coinbase")
                del coins[key]
                input_sats += coin[0]
                delta[coin[1]] -= coin[0]
                undo.append((key,coin))
            fee = input_sats-sum(o[1] for o in tx["outputs"])
            if fee<0:
                raise ValueError("negative fee")
            fees += fee
            burns += sum(o[1] for o in tx["outputs"] if not o[2])
            insert_outputs(b,tx["outputs"],False,coins,delta,undo)
        claimed = sum(o[1] for o in b["coinbase"])
        if claimed>b["subsidy_sat"]+fees:
            raise ValueError("coinbase includes excessive subsidy or fees")
        burns += sum(o[1] for o in b["coinbase"] if not o[2])
        insert_outputs(b,b["coinbase"],True,coins,delta,undo)
        if sum(c[0] for c in coins.values()) != sum(self.cohorts.values())+claimed-fees-burns:
            raise ValueError("UTXO quantity is not conserved")
        self.coins = coins
        self.cohorts.update(delta)
        self.undo.append((b,delta,undo))
        self.blocks[b["id"]] = b
        self.tip,self.height = b["id"],b["height"]
        return "applied"

    def rollback(self,tip):
        if tip!=self.tip or not self.undo:
            raise ValueError("rollback does not match tip")
        block,delta,undo = self.undo.pop()
        for key,coin in reversed(undo):
            if coin is None:
                del self.coins[key]
            else:
                self.coins[key] = coin
        self.cohorts.subtract(delta)
        self.tip,self.height = block["prev"],block["height"]-1


def amounts(cohorts, prices, cutoff):
    priced = partial = 0
    total = sum(cohorts.values())
    for day,sat in cohorts.items():
        value = visible_price(prices[day],cutoff)
        if value is not None:
            priced += sat
            partial += sat*value
    return [total,priced,partial if total==priced else None]


def run_model(cfg):
    seed,prices = cfg["seed"],cfg["prices"]
    a,b,fork = cfg["blocks"]
    l = Ledger(seed)
    results = []
    expected = {r[0]:r[1:] for r in cfg["cases"]}
    scenarios = []

    def check(name,cutoff,active=None):
        if active is None:
            active = l
        prefix = [record[0] for record in active.undo]
        direct = full_state(seed,prefix)
        full = Counter()
        total = priced = val = 0
        for sat,day,_,_ in direct.values():
            total += sat
            full[day] += sat
            price = visible_price(prices[day],cutoff)
            if price is not None:
                priced += sat
                val += sat*price
        ref = [total,priced,val if priced==total else None]
        result = amounts(active.cohorts,prices,cutoff)
        if direct!=active.coins or full!=active.cohorts or result!=ref or result!=expected.pop(name):
            raise AssertionError(f"{name}: incremental, full scan or frozen expected value mismatch")
        results.append({"case":name,"cutoff":cutoff,"tip":active.tip,"supply_sat":result[0],
                        "priced_sat":result[1],"realized_numerator":result[2],"exact_recompute":True})

    def reject(label,call,reason):
        before = (l.tip,l.height,l.coins.copy(),l.cohorts.copy(),len(l.undo),l.blocks.copy())
        try:
            call()
        except ValueError as e:
            if reason not in str(e):
                raise
        else:
            raise AssertionError(f"expected failure for {label}")
        after = (l.tip,l.height,l.coins,l.cohorts,len(l.undo),l.blocks)
        if before!=after:
            raise AssertionError(f"rejected operation changed state: {label}")
        scenarios.append(label)

    check("seed",1)
    l.add(a)
    check("a_fee_burn_and_coinbase",3)
    if l.add(a)!="replay":
        raise AssertionError("repeat application was not idempotent")
    reject("same-ID different payload",lambda:l.add({**a,"subsidy_sat":49}),"duplicate block")
    reject("nonparent block",lambda:l.add({**b,"prev":"wrong"}),"nonparent")
    tx = b["transactions"][0]
    for label,bad_inputs,why in [("missing prevout",["absent"],"missing prevout"),
                                 ("duplicate input",["a-output:0"]*2,"duplicate input"),
                                 ("immature coinbase",["coin-a:0"],"immature coinbase")]:
        reject(label,lambda:l.add({**b,"transactions":[{**tx,"inputs":bad_inputs}]}),why)
    l.add(b)
    check("b_no_price_asof_7",7)
    check("b_first_price_asof_9",9)
    check("b_revision_asof_14",14)
    check("b_replay_old_cutoff_asof_9",9)
    observed = [x for x in (a,b) if observable(x,7)]
    if [x["id"] for x in observed]!=["a","b"] or observable(b,5):
        raise AssertionError("receipt-based candidate tip mismatch")
    prior = Ledger(seed)
    for confirmed in observed[:-1]:
        prior.add(confirmed)
    check("two_confirmations_asof_7",7,prior)
    scenarios += ["missing price blocks exact valuation","late or insufficient confirmations", "idempotent same block"]
    reject("attempt to undo wrong tip",lambda:l.rollback("fork"),"does not match tip")
    l.rollback("b")
    check("undo_b",14)
    if observable(fork,9):
        raise AssertionError("later fork leaked through old clock")
    l.add(fork)
    check("fork_revision_asof_14",14)
    l.rollback("fork")
    check("undo_fork",14)
    l.add(b)
    check("replay_b_first_price",9)
    if expected:
        raise AssertionError("missing preregistered cases")
    return results,scenarios


def offline_only(event,_):
    if event.startswith("socket.") or event in ("subprocess.Popen","os.system","os.startfile"):
        raise RuntimeError("synthetic phase cannot use network or spawn processes")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("fixture",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    sys.addaudithook(offline_only)
    if a.fixture.stat().st_size>64*1024:
        raise ValueError("synthetic fixture oversized")
    cfg=json.loads(a.fixture.read_bytes())
    expect={"transactions":1000,"utxo":10000,"blocks":100,"cpu_seconds":60,
            "process_committed_bytes":268435456,"output_bytes":10485760}
    if cfg["limits"]!=expect:
        raise ValueError("frozen limits differ")
    measure = windows_job(expect)
    start=time.process_time()
    blocks=cfg["blocks"]
    txs=sum(1+len(b["transactions"]) for b in blocks)
    made=1+sum(len(b["coinbase"])+sum(len(tx["outputs"]) for tx in b["transactions"]) for b in blocks)
    # At most 16 passes/attempts through the fixture in this frozen harness.
    if len(blocks)*16>expect["blocks"] or txs*16>expect["transactions"] or made*16>expect["utxo"]:
        raise ValueError("synthetic fixture would exceed overall execution cardinality")
    results,failures=run_model(cfg)
    data=document({"cases":results,"safety_checks":failures,"fixture_blocks":len(blocks),"fixture_txs":txs,
                   "fixture_output_rows_with_seed":made,"limits":expect,"cardinality_pass_bound":16,
                   "resource_guard":"Windows Job Object and offline audit hook"})
    peak=measure()
    cpu=time.process_time()-start
    if len(data)>expect["output_bytes"] or peak>expect["process_committed_bytes"] or cpu>expect["cpu_seconds"]:
        raise RuntimeError("synthetic resource limit exceeded")
    with a.output.open("xb") as f:
        f.write(data)
    print(json.dumps({"cases":len(results),"safety_checks":len(failures),"cpu_seconds":cpu,"peak_commit_bytes":peak,
                      "output_bytes":len(data)}))


if __name__=="__main__":
    main()
