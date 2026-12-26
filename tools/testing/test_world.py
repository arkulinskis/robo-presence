"""The course physics must be the same in the browser (theme/assets/rp-world.js) and on the server (server_code/Course.py):
drives the same random steering through five weeks of mazes in both and compares.   python tools/testing/test_world.py   (needs node)"""
import json
import pathlib
import random
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
import os
os.environ["ANVIL_APP_YAML"] = str(PROJECT / "anvil.yaml")
sys.path[:0] = [str(HERE / "mock")]
import importlib, types  # noqa: E402
pkg = types.ModuleType("app"); pkg.__path__ = [str(PROJECT / "server_code")]; sys.modules["app"] = pkg
CO = importlib.import_module("app.Course")

JS = """
const fs = require('fs'); global.window = { RP: {} }; global.RP = window.RP;
eval(fs.readFileSync(process.argv[1], 'utf8'));
const jobs = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(jobs.map(j => {
  const w = new RP.VWorld(j.maze);
  out: for (const [n, a, b] of j.log) for (let i = 0; i < n; i++) { w.input(a / 20, b / 20); w.tick(); if (w.goalAt) break out; }
  return { s: w.s, goal: w.goalAt ? w.ms() : null, log: w.log };
})));
"""
rnd = random.Random(7)
jobs = []
for i in range(40):
    m = CO.maze("2026-W%02d" % (30 + i % 20))
    if i % 2:  # half of them get the finish somewhere on the way, so the times are compared too
        m = dict(m, goal=[m["start"][0] + 0.3, m["start"][1] + 0.1, 0.25])
    jobs.append({"maze": m, "log": [[rnd.randint(1, 90), rnd.randint(-20, 20), rnd.randint(-8, 20)] for _ in range(40)]})
r = subprocess.run(["node", "-e", JS, str(PROJECT / "theme" / "assets" / "rp-world.js")], input=json.dumps(jobs), capture_output=True, text=True)
assert r.returncode == 0, r.stderr
goals = 0
for j, b in zip(jobs, json.loads(r.stdout)):
    s = [j["maze"]["start"][0], j["maze"]["start"][1], j["maze"]["start"][2], 0.0, 0.0, 0, 0]
    got = CO.drive(j["maze"], j["log"])
    if b["goal"] is not None or got is not None:
        assert got is not None and got[0] == b["goal"], (got, b["goal"])
        goals += 1
        continue
    for n, a, f in j["log"]:
        for _ in range(n):
            CO.step(s, a / 20, f / 20, j["maze"]["walls"])
    assert all(abs(x - y) < 1e-4 for x, y in zip(s, b["s"])), (s, b["s"])
assert goals >= 5
print("WORLD OK: %d drives the same in the browser and on the server, %d of them with a finish time" % (len(jobs), goals))
