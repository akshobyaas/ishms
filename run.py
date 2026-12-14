import subprocess, sys, os, time, signal, argparse

BASE = os.path.dirname(os.path.abspath(__file__))
CMD  = [sys.executable, os.path.join(BASE, "manage.py")]

parser = argparse.ArgumentParser(description="Start ISHMS")
parser.add_argument("--interval", type=float, default=2.0)
parser.add_argument("--port", type=int, default=8000)
args = parser.parse_args()

procs = []


def start(cmd):
    p = subprocess.Popen(cmd, cwd=BASE)
    procs.append(p)
    return p


def shutdown(*_):
    print("\nShutting down...")
    for p in procs:
        p.terminate()
        try:
            p.wait(3)
        except subprocess.TimeoutExpired:
            p.kill()
    sys.exit(0)


signal.signal(signal.SIGINT, shutdown)
signal.signal(signal.SIGTERM, shutdown)

print("Starting ISHMS...\n" + "-"*40)

# Create / update the database before anything touches it.
if subprocess.run(CMD + ["migrate", "--noinput", "-v", "0"], cwd=BASE).returncode != 0:
    sys.exit("Database migration failed.")

collector = start(CMD + ["collect_telemetry", f"--interval={args.interval}"])
print(f"Collector -> PID {collector.pid}")

ADDR = f"127.0.0.1:{args.port}"
server = start(CMD + ["runserver", ADDR, "--noreload"])
print(f"Server    -> PID {server.pid}")

print("-"*40)
print(f"Dashboard -> http://{ADDR}")
print("Ctrl+C to stop\n" + "-"*40)

while True:
    time.sleep(2)
    if any(p.poll() is not None for p in procs):
        print("\nA process exited. Shutting down.")
        shutdown()