#!/usr/bin/env python3
"""Write the machine a run happened on, and the load at its start:

    tools/machine.py <out.json>
    tools/machine.py --end [--harness-changed] <out.json>
        # add the load at the run's end, and whether the harness changed
"""
import json
import os
import pathlib
import platform
import subprocess
import sys


def cpu_model():
    # lscpu names the vendor where /proc/cpuinfo has only ids (aarch64).
    try:
        lines = subprocess.run(
            ["lscpu"], capture_output=True, text=True, check=True, env={**os.environ, "LC_ALL": "C"}
        ).stdout.splitlines()
        fields = [(k.strip(), v.strip()) for k, v in (line.split(":", 1) for line in lines if ":" in line)]
        # A CPU with two kinds of core lists a model name for each.
        models = list(dict.fromkeys(v for k, v in fields if k == "Model name" and v != "-"))
        vendor = next((v for k, v in fields if k == "Vendor ID"), "")
        return " + ".join(models) or vendor or "unknown"
    except (OSError, subprocess.CalledProcessError):
        return platform.processor() or "unknown"


def os_name():
    try:
        for line in pathlib.Path("/etc/os-release").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip('"')
    except OSError:
        pass
    return platform.system()


def memory_gib():
    try:
        for line in pathlib.Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / 2**20, 1)
    except OSError:
        pass
    return None


def load():
    return list(os.getloadavg()) if hasattr(os, "getloadavg") else None


if sys.argv[1] == "--end":
    path = pathlib.Path(sys.argv[-1])
    out = json.loads(path.read_text(encoding="utf-8"))
    out["load_end"] = load()
    out["harness_changed"] = "--harness-changed" in sys.argv
else:
    path = pathlib.Path(sys.argv[1])
    out = {
        "cpu": cpu_model(),
        "arch": platform.machine(),
        "cores": os.cpu_count(),
        "memory_gib": memory_gib(),
        "os": os_name(),
        "kernel": platform.release(),
        "load_start": load(),
    }
path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
