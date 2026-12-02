"""Validasi lokal terkontrol v3. Hanya membersihkan proses yang dibuat skrip ini."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from benchmark_report import summarize, write_json
from common import Channel
from console_master import Coordinator
from console_master import suite


def wait_for(predicate, timeout=30):
    end = time.monotonic()+timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(.1)
    raise AssertionError("timeout kondisi validasi")


def main():
    os.chdir(ROOT)  # Pertahankan cwd subprocess Worker/Master dan folder hasil.
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=9)
    parser.add_argument("--pages",type=int,default=40)
    parser.add_argument("--delay",type=float,default=.005)
    parser.add_argument("--representative",action="store_true")
    parser.add_argument("--extended",action="store_true")
    a = parser.parse_args()
    root = Path("validation") / ("local_"+dt.datetime.now().strftime("%Y%m%d_%H%M%S_")+uuid.uuid4().hex[:6])
    root.mkdir(parents=True)
    checks = []
    children, streams = [], []
    c = Coordinator("127.0.0.1",0,0,root/"benchmark",environment="local_validation")
    c.settings.update(pages=a.pages, delay=a.delay, words=200, max_depth=max(300,a.pages),
                      hb_timeout=1.5,startup_timeout=15.,max_run_s=90.)
    def check(name, condition, details=None):
        checks.append(dict(check=name,passed=bool(condition),details=details))
        print("CHECK",name,"PASS" if condition else "FAIL",flush=True)
        write_current()
        if not condition:
            raise AssertionError(name)
    def write_current():
        (root/"checks.json").write_text(json.dumps(checks,indent=2),encoding="utf-8")
    env = dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONUNBUFFERED="1")
    try:
        c.start()
        for i in range(a.workers):
            stream = (root/f"worker_{i+1}.log").open("w",encoding="utf-8")
            streams.append(stream)
            children.append(subprocess.Popen([sys.executable,"-B","worker.py","--managed","--master",
                f"127.0.0.1:{c.port}","--name",f"LOCAL-{i+1:02}","--procs","2"],
                stdout=stream,stderr=subprocess.STDOUT,env=env))
        wait_for(lambda: len(c.available()) == a.workers,40)
        identities=[r["id"] for r in c.available()]
        pids=[p.pid for p in children]
        check("registry_standby",len(c.available())==a.workers)
        r1=c.run_baseline(1)
        r2=c.run_baseline(2)
        check("baselines",r1["success"] and r2["success"] and r1["content_digest"]==r2["content_digest"])
        ids=[]
        for n in (1,2,4,6,9):
            if n > a.workers:
                checks.append(dict(check=f"distributed_{n}",passed=None,details="resource tidak disediakan"))
                continue
            row=c.run_distributed(n)
            ids.append(row["session_id"])
            check(f"distributed_{n}",row["success"] and len(row["per_worker"])==n and row["standby_restored"]
                  and row["content_digest"]==r1["content_digest"],{k:row[k] for k in ("total_time_s","pages_ok","pages_failed")})
            check(f"standby_extra_{n}",len(c.available())==a.workers and len(c.current.workers) if c.current else len(c.available())==a.workers)
        check("unique_sessions",len(ids)==len(set(ids)))
        participants=c.select(min(3,a.workers))
        for mode in ("static","dynamic"):
            row=c.run_distributed(len(participants),"lb_"+mode,mode=mode,participants=participants,slowdown=4)
            check("slowdown_"+mode,row["success"] and row["simulation"]["slowdown"]==4)
        row=c.run_distributed(1,scenario="reset_after_slowdown")
        check("slowdown_reset",row["success"] and row["simulation"]["slowdown"]==1)
        if a.workers >= 2:
            for kind in ("crash","hang"):
                row=c.run_distributed(2,"fault_"+kind,fault=kind)
                check("fault_"+kind,row["success"] and any(e["requeued_urls"]>0 and e["recovery_s"] is not None
                      and e["fault_observed"]["kind"]==kind for e in row["fault_events"]),row["fault_events"])
                check("restored_"+kind,len(c.available())==a.workers and row["standby_restored"])
            row=c.run_distributed(2,"all_workers_fail",fault="crash",fault_all=True)
            check("all_workers_fail",not row["success"] and row["status"]=="aborted")
            check("restored_after_all_fail",len(c.available())==a.workers)
        # Master lama dalam mode CLI untuk memicu startup timeout tanpa mengarang peserta.
        result=subprocess.run([sys.executable,"-B","master.py","--host","127.0.0.1","--port","0",
            "--seed",c.seed,"--expected-workers","1","--startup-timeout","0.6","--out",str(root/"startup_timeout.json")],
            capture_output=True,text=True,timeout=15,env=env)
        timeout_row=json.loads((root/"startup_timeout.json").read_text(encoding="utf-8"))
        check("startup_timeout",result.returncode==1 and timeout_row["status"]=="aborted")
        # Koneksi sesi dengan ID run lama harus ditolak oleh listener yang sama.
        sock=socket.create_connection(("127.0.0.1",c.port),timeout=3)
        ch=Channel(sock)
        ch.send(dict(t="register",role="session",session_id=ids[0],worker_id=identities[0],cores=2,name="STALE"))
        check("reject_stale_session",ch.recv()["t"]=="error")
        ch.close()
        if a.representative:
            c.settings.update(pages=300,delay=.05,words=1500,max_depth=300)
            c.start_site()
            base=c.run_baseline(1,2)
            local=c.run_baseline(2,2)
            check("regression_300_baseline",base["success"] and local["success"])
            for n in (1,2,4,6,9):
                if n<=a.workers:
                    row=c.run_distributed(n,repeat=2)
                    check(f"regression_300_w{n}",row["success"] and row["content_digest"]==base["content_digest"],row["total_time_s"])
        summarize(c.root,c.rows)
        check("charts",len(list((c.root/"charts").glob("*.png")))==8)
        check("same_supervisors",[p.pid for p in children]==pids and all(p.poll() is None for p in children))
        result=subprocess.run([sys.executable,"-B","master.py","--interactive","--lan-ip","127.0.0.1",
            "--port","0","--site-port","0","--output-root",str(root/"interactive")],input="1\n0\n",
            text=True,capture_output=True,timeout=15,env=env)
        (root/"interactive.log").write_text(result.stdout+result.stderr,encoding="utf-8")
        check("interactive_start_exit",result.returncode==0 and "Website siap" in result.stdout and "Pengaturan Pengujian" in result.stdout)
        # Putus kontrol biasa: supervisor harus membangun registry lagi, bukan masuk ulang ke sesi lama.
        old=c.available()[0]
        old["channel"].close()
        wait_for(lambda:not c.registry[old["id"]]["connected"],5)
        wait_for(lambda:len(c.available())==a.workers,15)
        check("network_reconnect",any(r["id"]==old["id"] for r in c.available()))
        check("reconnected_new_session",c.run_distributed(1,scenario="after_reconnect")["success"])
        if a.extended:
            before=len(c.rows)
            suite(c,1,subset=a.workers<9,continue_on_error=True)
            runs=c.rows[before:]
            check("automatic_quick_suite",len(runs)==11 and all(r["success"] or r["status"]=="skipped" for r in runs))
            # Port konflik tidak boleh mematikan server yang sudah dimiliki coordinator utama.
            conflict=Coordinator("127.0.0.1",c.port,0,root/"port_conflict","local_validation")
            failed=False
            try:conflict.start()
            except OSError:failed=True
            finally:conflict.close()
            check("port_conflict_safe",failed and len(c.available())==a.workers)
            # Entry point Worker tanpa argumen: satu input alamat, hostname otomatis.
            stream=(root/"noargs_worker.log").open("w",encoding="utf-8")
            streams.append(stream)
            noargs=subprocess.Popen([sys.executable,"-B","worker.py"],stdin=subprocess.PIPE,
                stdout=stream,stderr=subprocess.STDOUT,text=True,env=env)
            children.append(noargs)
            noargs.stdin.write(f"127.0.0.1:{c.port}\n");noargs.stdin.flush()
            wait_for(lambda:len(c.available())==a.workers+1,15)
            extra=next(r for r in c.available() if r["id"] not in identities)
            extra["channel"].send({"t":"shutdown"})
            noargs.wait(15)
            wait_for(lambda:len(c.available())==a.workers,5)
            check("worker_noargs",noargs.returncode==0)
            for phase in ("standby","processing","hang"):
                trigger=root/("interrupt_"+phase)
                stream=(root/f"interrupt_{phase}.log").open("w",encoding="utf-8")
                streams.append(stream)
                process=subprocess.Popen([sys.executable,"-B",str(Path(__file__).with_name("validate_interrupt_worker.py")),"127.0.0.1",str(c.port),str(trigger),"AAA-INT"],stdout=stream,stderr=subprocess.STDOUT,env=env)
                children.append(process)
                wait_for(lambda:len(c.available())==a.workers+1,15)
                runthread=None
                if phase!="standby":
                    kwargs=dict(count=1 if phase=="processing" else 2,scenario="interrupt_"+phase)
                    if phase=="hang":kwargs["fault"]="hang"
                    runthread=threading.Thread(target=lambda:c.run_distributed(**kwargs))
                    runthread.start()
                    wait_for(lambda:c.current and bool(c.current.inflight),15)
                    if phase=="hang":
                        wait_for(lambda:any(w.fault_info for w in c.current.workers.values()),10)
                import psutil
                descendants=psutil.Process(process.pid).children(recursive=True)
                trigger.touch()
                process.wait(20)
                if runthread:runthread.join(20)
                wait_for(lambda:len(c.available())==a.workers,10)
                check("interrupt_"+phase,process.returncode==0 and all(not p.is_running() for p in descendants)
                      and (not runthread or not runthread.is_alive()))
            # Entry point Master persis tanpa argumen, bila port default tidak sedang dipakai.
            probes=[]
            ports_free=True
            try:
                from common import configure_listener
                for port in (8000,9000):
                    probe=socket.socket();probes.append(probe)
                    configure_listener(probe)
                    probe.bind(("127.0.0.1",port))
            except OSError:
                ports_free=False
            finally:
                for probe in probes:probe.close()
            if ports_free:
                result=subprocess.run([sys.executable,"-B","master.py"],input="127.0.0.1\n0\n",
                    text=True,capture_output=True,timeout=15,env=env)
                (root/"master_noargs.log").write_text(result.stdout+result.stderr,encoding="utf-8")
                check("master_noargs",result.returncode==0 and "Website siap" in result.stdout and "Pilih:" in result.stdout)
            else:
                checks.append(dict(check="master_noargs",passed=None,details="port default dipakai proses lain; tidak diubah"))
            summarize(c.root,c.rows)
    except Exception as e:
        checks.append(dict(check="validation_exception",passed=False,details=f"{type(e).__name__}: {e}"))
        raise
    finally:
        c.close()
        for process in children:
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                # Hanya PID yang dibuat skrip ini, bukan proses Python lain.
                import psutil
                owner=psutil.Process(process.pid)
                owned=owner.children(recursive=True)
                for child in reversed(owned):
                    try:child.terminate()
                    except psutil.NoSuchProcess:pass
                process.terminate()
                process.wait(5)
                checks.append(dict(check="forced_cleanup",passed=False,details=process.pid))
        for stream in streams:stream.close()
        checks.append(dict(check="owned_processes_exited",passed=all(p.poll() is not None for p in children)))
        write_current()
        print("VALIDATION OUTPUT",root.resolve(),flush=True)


if __name__=="__main__":
    main()
