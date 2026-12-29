import subprocess, sys, time
busy = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(int(sys.argv[1]))]
end, runs, bad = time.monotonic() + 480, 0, 0
try:
    while time.monotonic() < end:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_roi_templates.py"], capture_output=True, text=True, errors="replace")
        runs += 1
        if r.returncode:
            bad += 1
            if bad <= 3:
                print(r.stdout[-6000:], r.stderr[-1500:], flush=True)
finally:
    for b in busy:
        b.kill()
print("RESULT", runs, "runs,", bad, "failed", flush=True)
