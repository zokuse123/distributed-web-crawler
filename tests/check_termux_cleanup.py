import sys,time,multiprocessing as mp,json,uuid
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import psutil, worker_supervisor
class Restricted:
    @staticmethod
    def Process(pid):raise PermissionError('injeksi enumerasi /proc ditolak')
def sleep_forever():
    while True:time.sleep(.2)
def main():
    import os
    os.chdir(ROOT)
    out=Path('validation')/('termux_cleanup_'+uuid.uuid4().hex[:8]);out.mkdir()
    child=mp.get_context('spawn').Process(target=sleep_forever)
    cancel=mp.get_context('spawn').Event();child.start();pid=child.pid
    started=time.monotonic()
    with patch.object(worker_supervisor,'process_library',return_value=Restricted()):
        worker_supervisor.stop_child(child,cancel)
    result={'passed':not psutil.pid_exists(pid),'owned_pid':pid,'elapsed_s':time.monotonic()-started,'injected':'PermissionError saat enumerasi process; bukan tes Android'}
    (out/'check.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('FORCED CLEANUP CHECK',result,out)
    assert result['passed']
if __name__=='__main__':main()
