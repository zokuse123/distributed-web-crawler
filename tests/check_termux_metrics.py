import sys,os,time,json,subprocess,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from console_master import Coordinator
from tests.validate_runtime import wait_for

def main():
    os.chdir(ROOT)
    root=Path('validation')/('termux_metrics_'+uuid.uuid4().hex[:8]);root.mkdir()
    c=Coordinator('127.0.0.1',0,0,root/'benchmark','local_validation')
    c.settings.update(pages=40,delay=.03,words=100,hb_timeout=2.)
    children=[];streams=[];checks=[]
    try:
        c.start()
        modes={'CPU-BLOCKED':"import psutil\ndef denied(*a,**k): raise PermissionError('injeksi /proc/stat')\npsutil.cpu_percent=denied\n",'IMPORT-BLOCKED':"import sys,importlib.abc\nclass Deny(importlib.abc.MetaPathFinder):\n def find_spec(self,fullname,path=None,target=None):\n  if fullname=='psutil': raise PermissionError('injeksi import psutil /proc')\nsys.meta_path.insert(0,Deny())\n"}
        for name,content in modes.items():
            injection=root/name;injection.mkdir()
            (injection/'sitecustomize.py').write_text(content,encoding='utf-8')
            log=(root/(name+'.log')).open('w',encoding='utf-8');streams.append(log)
            children.append(subprocess.Popen([sys.executable,'-B','worker.py','--managed','--master',f'127.0.0.1:{c.port}','--name',name],stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONPATH=str(injection.resolve()),PYTHONDONTWRITEBYTECODE='1')))
        wait_for(lambda:len(c.available())==2,20)
        time.sleep(9) # Melebihi timeout registry8; heartbeat harus tetap aktif tanpa sensor.
        checks.append({'check':'heartbeat_with_sensor_failures','passed':len(c.available())==2 and all(time.monotonic()-r['last_heartbeat']<3 for r in c.available())})
        row=c.run_distributed(2)
        checks.append({'check':'crawl_and_standby','passed':row['success'] and row['standby_restored'] and row['pages_ok']==40})
        checks.append({'check':'null_cpu_preserve_memory','passed':all(w['cpu_avg'] is None for w in row['per_worker']) and next(w for w in row['per_worker'] if w['name'].startswith('CPU-BLOCKED'))['mem_avg'] is not None and next(w for w in row['per_worker'] if w['name'].startswith('IMPORT-BLOCKED'))['mem_avg'] is None})
        # Fault dengan sensor/import tetap gagal; fitur inti tidak boleh bergantung pada sensor.
        for kind in ('crash','hang'):
            row=c.run_distributed(2,'fault_'+kind,fault=kind)
            checks.append({'check':'fault_'+kind,'passed':row['success'] and row['standby_restored'] and row['retries']>0})
        print('INJECTION_CHECKS',checks,flush=True)
        assert all(r['passed'] for r in checks)
    finally:
        c.close()
        for p in children:p.wait(20)
        for stream in streams:stream.close()
        checks.append({'check':'cleanup','passed':all(p.poll() is not None for p in children)})
        (root/'checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
        print('INJECTION_OUTPUT',root.resolve(),flush=True)
if __name__=='__main__':main()
