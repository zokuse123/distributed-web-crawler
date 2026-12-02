"""Helper validasi: injeksi KeyboardInterrupt pada supervisor milik validasi saja."""
import _thread
from pathlib import Path
import sys
import threading
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worker_supervisor import supervise


def main():
    host, port, trigger, name = sys.argv[1:]
    def interrupt():
        while not Path(trigger).exists():
            time.sleep(.05)
        _thread.interrupt_main()
    threading.Thread(target=interrupt, daemon=True).start()
    try:
        supervise(host,int(port),name,2)
    except KeyboardInterrupt:
        print("KEYBOARD_INTERRUPT_CLEAN",flush=True)


if __name__ == "__main__":
    main()
