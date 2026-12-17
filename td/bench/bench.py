"""Drive TouchDesigner from the terminal: no clicking, no camera. Standard library only.

    python3 td/bench/bench.py start                      open a blank project that listens for scripts
    python3 td/bench/bench.py run my_test.py             run a script inside it and print its output
    python3 td/bench/bench.py look td/build_lens.py      build hands + effect, feed fake hands; prints errors, node
                                                         warnings and fps, saves idle.png and hands.png
    python3 td/bench/bench.py stop                       close it (only the one it opened)

A script runs once. If it defines a generator main(), each `yield` waits one frame. Files live in cache/td_bench/.
"""
import os
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(REPO, "cache", "td_bench")
QUEUE = os.path.join(WORK, "queue")
PID = os.path.join(WORK, "pid")
APP = "/Applications/TouchDesigner.app/Contents"
BLANK = f"{APP}/Resources/tfs/Samples/Setup/Base/NewProject.toe"
TIMEOUT = 300

RUNNER = '''# Runs queued scripts one at a time; a generator main() advances one step per frame.
import contextlib, glob, io, os, traceback
QUEUE = "__QUEUE__"
JOB = {}

def finish():
    with open(JOB["path"] + ".tmp", "w") as f:
        f.write(JOB["out"].getvalue())
    os.rename(JOB["path"] + ".tmp", JOB["path"][:-3] + ".out")
    JOB.clear()

def start(path):
    code = open(path).read()
    os.rename(path, path + ".ran")
    JOB.update(path=path, out=io.StringIO(), steps=None)
    names = {"__name__": "__bench__", "op": op, "project": project, "absTime": absTime, "app": app, "run": run}
    exec(compile(code, path, "exec"), names)
    JOB["steps"] = names["main"]() if "main" in names else None

def onFrameStart(frame):
    waiting = [] if JOB else sorted(glob.glob(QUEUE + "/*.py"))
    if not JOB and not waiting:
        return
    buffer = JOB.get("out")
    try:
        if waiting:
            with contextlib.redirect_stdout(io.StringIO()) as early:
                start(waiting[0])
            JOB["out"].write(early.getvalue())
        else:
            with contextlib.redirect_stdout(buffer):
                next(JOB["steps"])
        if JOB["steps"] is not None:
            return
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc(file=JOB["out"])
    finish()
'''

LOOK = '''
import runpy, sys, time
sys.path.insert(0, "__BENCH__")
from fakehand import hand, message
import td
BUILD, WORK, HANDS = "__BUILD__", "__WORK__", "__HANDS__"
root = op("/project1")
fake = root.op("fake") or root.create(td.textDAT, "fake")
fake.text = message()
runpy.run_path(HANDS, run_name="look")["build"]()
op("/project1/cvs_hands/mp_hands").par.dat = fake.path
made = runpy.run_path(BUILD, run_name="look")["build"](viewer=False)
name = made.parent().name if made is not None else "cvs_" + BUILD.split("build_")[-1][:-3]

def main():
    comp = op("/project1/" + name)
    out = comp.op("OUT")
    def show(seconds, hands):
        n = int(seconds * 60); t0 = time.perf_counter()
        for i in range(n):
            fake.text = message(*hands(i / n)); yield; out.cook()
        print("fps", round(n / (time.perf_counter() - t0), 1))
    for _ in range(90):                      # shaders compile here, so it doesn't count towards the fps
        yield; out.cook()
    yield from show(3, lambda t: [])
    out.save(WORK + "/idle.png")
    yield from show(4, lambda t: [hand("Right", .75 - .2 * t, .65, roll=25 * t), hand("Left", .25, .65, spread=.8, pinch=.5 < t < .6)])
    out.save(WORK + "/hands.png")
    for o in comp.findChildren():
        if o.errors() or o.warnings(): print(o.path, o.errors()[:300], o.warnings()[:200])
        if o.name.endswith("_info") and "ERROR" in getattr(o, "text", ""): print(o.path, o.text[:600])
    print("saved", WORK + "/idle.png", WORK + "/hands.png")
'''


def running():
    if not os.path.exists(PID):
        return None
    pid = int(open(PID).read())
    command = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    return pid if "TouchDesigner" in command else None


def make_project():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(QUEUE)
    toe = os.path.join(WORK, "bench.toe")
    shutil.copy(BLANK, toe)
    subprocess.run([f"{APP}/MacOS/toeexpand", toe], capture_output=True)      # exits 1 even when it works
    folder = os.path.join(toe + ".dir", "project1")
    os.makedirs(folder, exist_ok=True)
    text = RUNNER.replace("__QUEUE__", QUEUE).encode()
    header = b"2\n*" + bytes.fromhex("0000000100000001000000010000000100000002")
    with open(os.path.join(folder, "runner.text"), "wb") as f:
        f.write(header + len(text).to_bytes(4, "big") + text)
    with open(os.path.join(folder, "runner.n"), "w") as f:
        f.write("DAT:execute\ntile 0 0 130 90\nflags =  parlanguage 0\nend\n")
    with open(os.path.join(folder, "runner.parm"), "w") as f:
        f.write("?\nframestart 0 on\nlanguage 0 python\n?\n")
    with open(toe + ".toc", "a") as f:
        f.write("".join(f"project1/runner.{k}\n" for k in ("n", "parm", "text")))
    os.remove(toe)
    subprocess.run([f"{APP}/MacOS/toecollapse", toe], capture_output=True)
    if not os.path.exists(toe):
        sys.exit("could not build the bench project")
    return toe


def start():
    if running():
        return print("already running")
    process = subprocess.Popen([f"{APP}/MacOS/TouchDesigner", make_project()], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    with open(PID, "w") as f:
        f.write(str(process.pid))
    print(send("print('TouchDesigner', app.build, 'ready')"), end="")


def send(code):
    if not running():
        sys.exit("not running: python3 td/bench/bench.py start")
    path = os.path.join(QUEUE, f"{time.time_ns()}.py")
    with open(path + ".new", "w") as f:
        f.write(code)
    os.rename(path + ".new", path)
    result, end = path[:-3] + ".out", time.time() + TIMEOUT
    while not os.path.exists(result):
        if time.time() > end or not running():
            sys.exit("no answer: TouchDesigner closed, is showing a dialog, or the script never finished")
        time.sleep(0.1)
    return open(result).read()


def stop():
    pid = running()
    if pid is None:
        return print("not running")
    os.kill(pid, signal.SIGTERM)
    while running():
        time.sleep(0.1)
    os.remove(PID)
    print("closed")


def main(args):
    command, rest = (args[0], args[1:]) if args else ("", [])
    if command == "start":
        start()
    elif command == "stop":
        stop()
    elif command == "run" and rest:
        print(send(open(rest[0]).read()), end="")
    elif command == "look" and rest:
        code = LOOK
        for key, value in (("__BENCH__", HERE), ("__BUILD__", os.path.abspath(rest[0])), ("__WORK__", WORK),
                           ("__HANDS__", os.path.join(REPO, "td", "build_hands.py"))):
            code = code.replace(key, value)
        print(send(code), end="")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
