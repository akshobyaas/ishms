import subprocess, sys, os, time, signal, argparse

BASE = os.path.dirname(os.path.abspath(__file__))
CMD  = [sys.executable, os.path.join(BASE, "manage.py")]

parser = argparse.ArgumentParser(description="Start ISHMS")
parser.add_argument("--interval", type=float, default=2.0)
parser.add_argument("--port", type=int, default=8000)
args = parser.parse_args()

procs = []


# ── Children must never outlive run.py ────────────────────────────────────────
# Ctrl+C runs shutdown() below, but if run.py is killed outright (terminal
# window closed, Task Manager, kill -9) that handler never runs, and the
# collector and server would keep going: duplicate readings and a busy port on
# the next start. Let the operating system stop them instead.

def _kill_children_with_parent_windows():
    """Put run.py in a Job Object that kills every process in it when run.py exits."""
    import ctypes
    from ctypes import wintypes

    class BASIC_LIMITS(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class EXTENDED_LIMITS(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", BASIC_LIMITS), ("IoInfo", IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.GetCurrentProcess.restype = wintypes.HANDLE

    job = k32.CreateJobObjectW(None, None)
    limits = EXTENDED_LIMITS()
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    ok = (job
          and k32.SetInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                                          ctypes.byref(limits), ctypes.sizeof(limits))
          and k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()))
    # The handle is deliberately never closed: Windows closes it when run.py
    # exits, for any reason, and that kills the children (they inherit the job).
    return bool(ok)


def _linux_parent_death_signal():
    """Runs in each child before exec: get SIGTERM when run.py dies."""
    import ctypes
    PR_SET_PDEATHSIG = 1
    ctypes.CDLL("libc.so.6", use_errno=True).prctl(PR_SET_PDEATHSIG, signal.SIGTERM)


_popen_extra = {}
if os.name == "nt":
    if not _kill_children_with_parent_windows():
        print("Warning: could not tie child processes to run.py; stop it with Ctrl+C.")
elif sys.platform.startswith("linux"):
    _popen_extra["preexec_fn"] = _linux_parent_death_signal
# On macOS, closing the terminal already sends SIGHUP to the whole process group.


def start(cmd):
    p = subprocess.Popen(cmd, cwd=BASE, **_popen_extra)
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
if hasattr(signal, "SIGHUP"):
    signal.signal(signal.SIGHUP, shutdown)      # terminal closed (macOS / Linux)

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