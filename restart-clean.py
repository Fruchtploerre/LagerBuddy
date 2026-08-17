#!/usr/bin/env python3
"""DB fix + rebuild + clean start."""
import os, shutil, subprocess

print("=== 1. Stop ===")
r = subprocess.run(["docker", "compose", "down"], capture_output=True, text=True, cwd="/opt/lager-app", timeout=30)
print(r.stdout[-300:])

print("=== 2. Clean volume ===")
host_data = "/opt/lager-app/data"
for e in os.listdir(host_data):
    p = os.path.join(host_data, e)
    if os.path.isdir(p): shutil.rmtree(p); print(f"  remove dir: {p}")
    else: os.remove(p); print(f"  remove file: {p}")
os.makedirs(host_data, exist_ok=True)

print("=== 3. Build & start ===")
r2 = subprocess.run(["docker", "compose", "up", "-d", "--build"], capture_output=True, text=True, cwd="/opt/lager-app", timeout=180)
if r2.returncode != 0:
    print("ERROR:", r2.stderr[-500:])
else:
    print(r2.stdout[-300:] if len(r2.stdout)>300 else r2.stdout)
    print("DONE!")
