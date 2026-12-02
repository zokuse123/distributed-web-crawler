import sys, os, subprocess, time, json, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from console_master import Coordinator, suite
from tests.validate_runtime import wait_for

def main():
    os.chdir(ROOT)
    root=Path('validation')/('benchmark_modes_'+uuid.uuid4().hex[:8])
    root.mkdir()
    c=Coordinator('127.0.0.1',0,0,root/'benchmark','local_validation')
    c.settings.update(pages=20,delay=.003,words=100,hb_timeout=1.5,startup_timeout=15.)
    processes=[];streams=[];checks=[]
    try:
        c.start()
        for i in range(9):
            stream=(root/f'worker{i}.log').open('w',encoding='utf-8');streams.append(stream)
            processes.append(subprocess.Popen([sys.executable,'-B','worker.py','--managed','--master',f'127.0.0.1:{c.port}','--name',f'FULL-{i}','--procs','2'],stdout=stream,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')))
        wait_for(lambda:len(c.available())==9,40)
        suite(c,3,continue_on_error=True)
        checks.append({'check':'full_33_scenarios','passed':len(c.rows)==33 and all(r['success'] for r in c.rows)})
        for r in c.available()[2:]:r['channel'].send({'t':'shutdown'})
        wait_for(lambda:len(c.available())==2,15)
        count=len(c.rows)
        suite(c,1,subset=True,continue_on_error=True)
        subset=c.rows[count:]
        checks.append({'check':'explicit_subset','passed':len(subset)==11 and sum(r['status']=='skipped' for r in subset)==3 and all(r['success'] or r['status']=='skipped' for r in subset)})
        print('MODE_CHECKS',checks,flush=True)
        if not all(r['passed'] for r in checks):raise AssertionError('benchmark mode failure')
    finally:
        c.close()
        for p in processes:p.wait(20)
        for s in streams:s.close()
        checks.append({'check':'owned_cleanup','passed':all(p.poll() is not None for p in processes)})
        (root/'checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
        print('MODE_OUTPUT',root.resolve(),flush=True)

if __name__=='__main__':main()
