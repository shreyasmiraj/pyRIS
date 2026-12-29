import json, os, sys, tempfile, threading, time, collections
from pathlib import Path
f = Path(tempfile.mkdtemp()) / "a.json"; f.write_text("{}"); stop = False; errs = collections.Counter(); w = collections.Counter()
def writer():
    n = f.with_name("a.json.tmp")
    while not stop:
        n.write_text(json.dumps({"x": "y" * 2000}))
        for _ in range(25):
            try: os.replace(n, f); w["ok"] += 1; break
            except PermissionError: w["denied"] += 1; time.sleep(0.001)
t = threading.Thread(target=writer); t.start(); end = time.time() + 40
while time.time() < end:
    try: f.read_text(); errs["read"] += 1
    except OSError as e: errs[type(e).__name__ + str(getattr(e, "winerror", ""))] += 1
stop = True; t.join(); print(sys.platform, sys.version, dict(errs), dict(w))
