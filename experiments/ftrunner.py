#!/usr/bin/env python3
"""Experiment runner for the k=4 fat-tree and the training-round workload
(Chunk 8; pre-registration LOG.md 2026-11-30). Same structure as
experiments/runner.py (one run = fresh network + fresh controller + one seeded
schedule; campaigns are block-randomised with paired seeds; rootless through
scripts/userns.sh), with the fat-tree (topologies/fattree.py), FABRIC_TOPO=
fattree for the controller, and experiments/allreduce.py for the rounds.

Per run: schedule.json, meta.json (pins, moves, feature probes, degrade, ping,
sysctls, boot_id, errors), counters.json (TCP MIB of every host at start/end),
coord_rounds.csv (round t_start / t_done), ring_<R>.csv and ring_<R>_bytes.csv
(per-receiver round times and byte series), iperf JSON of the background
elephants, policy_log.jsonl and controller.log, edge flow dumps and tc stats.
experiments/ftmetrics.py turns it into run_summary.json / runs.csv.

  python3 experiments/ftrunner.py campaign --controllers ecmp,hedera,cooldown,\\
      costaware_formula,costaware_ml --scenario ring8 --runs 10 --seed 1 \\
      --mbps 100 --queue 200 --sysctl net.ipv4.tcp_congestion_control=cubic,\\
      net.ipv4.tcp_recovery=1 --cost-models models/chunk8 --out results/ft/<name>
  python3 experiments/ftrunner.py replay --spec <jobs.json> --mbps 100 --queue 200 --out ...
"""

import argparse
import csv
import hashlib
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from experiments.gate import SYSCTLS, step, wait_port  # noqa: E402
from experiments.runner import (CMD_PORT, LOCAL_PORT_RANGE, OF_PORT, VENV_PY,  # noqa: E402
                                ctl_cmd, tcp_counters)

AR = os.path.join(REPO, "experiments", "allreduce.py")


def flow_of(e):
    return dict(src=e["src_ip"], dst=e["dst_ip"], sport=e["sport"], dport=e["dport"])


def run(a):
    import faulthandler
    from mininet.log import setLogLevel
    from topologies.fattree import build_net, degrade_cmd, start_net

    setLogLevel("warning")
    rd = os.path.abspath(a.run_dir)
    sched = json.load(open(os.path.join(rd, "schedule.json")))
    D = sched["duration"]
    faulthandler.dump_traceback_later(D + 200, exit=True)
    meta = dict(run_id=os.path.basename(rd), controller=a.controller, topo="fattree",
                scenario=sched["scenario"], condition=sched["condition"], seed=sched["seed"],
                duration_s=D, queue_pkts=a.queue, mbps=a.mbps,
                spine_delay_ms=list(sched["spine_delay_ms"]),
                sysctl_set=dict(sched.get("sysctl") or {}), uid=os.getuid(),
                userns=os.environ.get("SDN_USERNS_INNER") == "1", kernel=os.uname().release,
                t_wall_start=time.time(), errors=[],
                boot_id=open("/proc/sys/kernel/random/boot_id").read().strip())
    ctl_env = dict(FABRIC_TOPO="fattree", FABRIC_LINK_MBPS="%g" % a.mbps,
                   FABRIC_SPINE_DELAYS_MS=",".join("%g" % x for x in meta["spine_delay_ms"]))
    if a.cost_models:
        ctl_env["COST_MODEL_DIR"] = os.path.abspath(a.cost_models)
    meta["controller_env"] = dict(ctl_env)
    ctl_log = open(os.path.join(rd, "controller.log"), "w")
    ctl = subprocess.Popen([VENV_PY, os.path.join(REPO, "controllers", "run.py"),
                            "--ofp-tcp-listen-port", str(OF_PORT),
                            os.path.join(REPO, "controllers", a.controller + ".py")],
                           stdout=ctl_log, stderr=subprocess.STDOUT,
                           env=dict(os.environ, FABRIC_CMD_PORT=str(CMD_PORT),
                                    FABRIC_LOG_DIR=rd, **ctl_env))
    procs, counters, net = [], {}, None
    try:
        if not (wait_port(OF_PORT, 20) and wait_port(CMD_PORT, 5)):
            raise RuntimeError("controller did not start, see controller.log")
        net = build_net(controller_port=OF_PORT)
        meta["tc_setup"] = start_net(net, mbps=a.mbps, queue=a.queue,
                                     core_delay_ms=tuple(meta["spine_delay_ms"]))
        for _ in range(150):
            st = ctl_cmd({"cmd": "status"})
            if st.get("ready"):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("switches not configured: %s" % st)
        meta["controller_app"] = st.get("app")
        step("switches configured")
        H = {h.name: h for h in net.hosts}
        # reachability (and ARP through the controller): every host to the
        # host with the same position in the next pod
        meta["ping"] = {}
        for n in range(1, 17):
            d = (n + 3) % 16 + 1
            out = H["h%d" % n].cmd("ping -c 2 -i 0.2 -W 2 10.0.0.%d" % d)
            ok = " 0% packet loss" in out
            meta["ping"]["h%d-h%d" % (n, d)] = ok
            if not ok:
                raise RuntimeError("ping h%d -> h%d failed:\n%s" % (n, d, out))
        meta["n_arp"] = ctl_cmd({"cmd": "status"}).get("n_arp")
        for h in H.values():
            h.cmd("ip tcp_metrics flush all")
            h.cmd("sysctl -qw net.ipv4.ip_local_port_range='%s'" % LOCAL_PORT_RANGE)
            for k, v in meta["sysctl_set"].items():
                out = h.cmd("sysctl -qw %s=%s 2>&1" % (k, v)).strip()
                if out:
                    raise RuntimeError("sysctl %s=%s on %s: %s" % (k, v, h.name, out))
        meta["sysctl_hosts"] = {n: {k: h.cmd("sysctl -n %s 2>&1" % k).strip()
                                    for k in ("net.ipv4.tcp_congestion_control",
                                              "net.ipv4.tcp_recovery",
                                              "net.ipv4.tcp_slow_start_after_idle")}
                                for n, h in sorted(H.items())}
        meta["sysctl"] = {k: H["h1"].cmd("sysctl -n %s 2>&1" % k).strip() for k in SYSCTLS}
        step("ping ok, sysctls set")

        flows = {e["id"]: e for e in sched["ring"] + sched["elephants"]}
        meta["pins"] = []
        for p in sched["pins"]:
            r = ctl_cmd({"cmd": "pin", "flow": flow_of(flows[p["flow"]]), "spine": p["spine"]})
            meta["pins"].append(dict(p, reply=r))
            if not r.get("ok"):
                raise RuntimeError("pin failed: %s" % r)

        # ---- receivers and servers ------------------------------------------
        for e in sched["ring"]:
            procs.append(H[e["dst"]].popen(
                ["python3", AR, "recv", "--port", str(e["dport"]),
                 "--out", os.path.join(rd, "ring_%s.csv" % e["id"]),
                 "--series", os.path.join(rd, "ring_%s_bytes.csv" % e["id"])],
                stdout=subprocess.DEVNULL, stderr=open(os.path.join(rd, "recv_%s.log" % e["id"]), "w")))
        servers = []
        for e in sched["elephants"]:
            servers.append(H[e["dst"]].popen(
                ["iperf3", "-s", "-1", "-J", "-i", "0.1", "-p", str(e["dport"])],
                stdout=open(os.path.join(rd, "iperf_server_%s.json" % e["id"]), "w"),
                stderr=subprocess.STDOUT))
        time.sleep(1.0)
        sock = os.path.join("/tmp", "coord-%d.sock" % os.getpid())
        t0 = time.time() + 3.0
        meta["t0"] = t0
        coord = subprocess.Popen(
            ["python3", AR, "coord", "--sock", sock, "--n", str(len(sched["ring"])),
             "--t0", "%.6f" % t0, "--duration", str(D - 2 * 0), "--gap", str(sched["gap"]),
             "--bytes", str(sched["round_bytes"]), "--out", os.path.join(rd, "coord_rounds.csv")],
            stdout=subprocess.DEVNULL, stderr=open(os.path.join(rd, "coord.log"), "w"))
        time.sleep(0.3)
        for e in sched["ring"]:
            procs.append(H[e["src"]].popen(
                ["python3", AR, "send", "--dst", e["dst_ip"], "--port", str(e["dport"]),
                 "--sport", str(e["sport"]), "--coord", sock, "--flow", e["id"]],
                stdout=subprocess.DEVNULL, stderr=open(os.path.join(rd, "send_%s.log" % e["id"]), "w")))
        counters["start"] = {"t": time.time(), **{n: tcp_counters(h) for n, h in H.items()}}
        step("receivers, coordinator and senders started")

        # ---- timeline ----------------------------------------------------------
        ev = []
        for e in sched["elephants"]:
            ev.append((e["start"], "bg", e))
        if sched.get("degrade"):
            ev.append((sched["degrade"]["at"], "degrade", sched["degrade"]))
        for pr in sched.get("probes", []):
            ev.append((pr["at"], "probe", pr))
        ev.sort(key=lambda x: (x[0], x[1]))
        clients = []
        meta["elephant_start"], meta["probes"], meta["moves"] = {}, [], []
        for at, kind, x in ev:
            time.sleep(max(0.0, t0 + at - time.time()))
            if kind == "bg":
                meta["elephant_start"][x["id"]] = time.time()
                clients.append(H[x["src"]].popen(
                    ["iperf3", "-c", x["dst_ip"], "-p", str(x["dport"]), "-t", str(x["duration"]),
                     "--cport", str(x["sport"]), "-J", "-i", "0.1", "--fq-rate", x["pacing"]],
                    stdout=open(os.path.join(rd, "iperf_client_%s.json" % x["id"]), "w"),
                    stderr=subprocess.STDOUT))
            elif kind == "degrade":
                sw = [s for s in net.switches if s.name == x["intf"].split("-")[0]][0]
                c = degrade_cmd(x["intf"], x["mbps"])
                out = sw.cmd(c + " 2>&1").strip()
                r = ctl_cmd({"cmd": "capacity", "link": [x["dpid"], x["port"]], "mbps": x["mbps"]})
                meta["degrade"] = dict(x, t=time.time(), cmd=c, tc_out=out, reply=r)
                if out:
                    meta["errors"].append("degrade: %s" % out)
                step("degraded %s to %g Mbit/s" % (x["intf"], x["mbps"]))
            elif kind == "probe":
                # dataset: the controller's feature record for flow -> `to`,
                # then (move runs only) the move itself
                f = flow_of(flows[x["flow"]])
                feat = ctl_cmd({"cmd": "features", "flow": f, "to": x["to"]})
                rec = dict(x, t=time.time(), features=feat)
                if x.get("move"):
                    r = ctl_cmd({"cmd": "move", "flow": f, "spine": x["to"]})
                    rec["reply"] = r
                    if not r.get("ok"):
                        meta["errors"].append("move failed: %s" % r)
                meta["probes"].append(rec)
                step("probe %s -> %d move=%s" % (x["flow"], x["to"], x.get("move")))
        try:
            coord.wait(timeout=max(1.0, t0 + D + 40 - time.time()))
        except subprocess.TimeoutExpired:
            meta["errors"].append("coordinator did not finish")
            coord.kill()
        if coord.returncode:
            meta["errors"].append("coordinator rc=%s (see coord.log)" % coord.returncode)
        for c in clients:
            try:
                c.wait(timeout=max(1.0, t0 + D + 20 - time.time()))
            except subprocess.TimeoutExpired:
                meta["errors"].append("iperf3 client did not exit")
        for s in servers:
            try:
                s.wait(timeout=10)
            except subprocess.TimeoutExpired:
                meta["errors"].append("iperf3 server did not exit")
        counters["end"] = {"t": time.time(), **{n: tcp_counters(h) for n, h in H.items()}}
        meta["t_clients_end"] = time.time()
        step("rounds and clients done")
        meta["controller_events"] = ctl_cmd({"cmd": "events"}).get("events")
        with open(os.path.join(rd, "ovs_stats.txt"), "w") as f:
            for sw in net.switches:
                for what in (["dump-group-stats", "dump-flows"] if sw.name.startswith("e")
                             else ["dump-ports"]):
                    f.write("== %s %s\n%s" % (sw.name, what, sw.cmd(
                        "ovs-ofctl -O OpenFlow13 %s %s" % (what, sw.name))))
        with open(os.path.join(rd, "tc_stats.txt"), "w") as f:
            for sw in net.switches:
                for intf in sw.intfList():
                    if intf.name != "lo":
                        f.write("== %s\n%s" % (intf.name, sw.cmd("tc -s qdisc show dev %s"
                                                                  % intf.name)))
    except Exception as exc:
        meta["errors"].append("%s: %s" % (type(exc).__name__, exc))
        raise
    finally:
        for p in procs + [locals().get("coord")]:
            try:
                if p is not None and p.poll() is None:
                    p.send_signal(signal.SIGINT)
                    p.wait(timeout=5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        if net is not None:
            net.stop()
        ctl.terminate()
        try:
            ctl.wait(timeout=5)
        except subprocess.TimeoutExpired:
            ctl.kill()
        ctl_log.close()
        meta["t_wall_end"] = time.time()
        with open(os.path.join(rd, "meta.json"), "w") as f:
            json.dump(meta, f, indent=1, sort_keys=True)
        with open(os.path.join(rd, "counters.json"), "w") as f:
            json.dump(counters, f, sort_keys=True)


def postprocess(rd):
    subprocess.run([VENV_PY, os.path.join(REPO, "experiments", "ftmetrics.py"), "run", rd],
                   check=True, stdout=subprocess.DEVNULL)
    big = [os.path.join(rd, f) for f in os.listdir(rd)
           if (f.startswith(("iperf_", "policy_log", "ring_")) and
               f.endswith((".json", ".jsonl", "_bytes.csv"))) or f == "ovs_stats.txt"]
    if big:
        subprocess.run(["gzip", "-f"] + big, check=True)


def setting(a, s):
    if a.sysctl:
        s["sysctl"] = dict(kv.split("=", 1) for kv in a.sysctl.split(","))
    if a.spine_delays:
        s["spine_delay_ms"] = [float(x) for x in a.spine_delays.split(",")]
    return s


def campaign(a):
    from experiments.fttraffic import make_schedule
    ctrls = a.controllers.split(",")
    rng = random.Random(a.seed * 7919 + 17)
    order = []
    for rep in range(1, a.runs + 1):
        block = list(ctrls)
        rng.shuffle(block)
        order += [(rep, k) for k in block]
    jobs = [dict(run_id="%s-r%02d" % (k, rep), controller=k, condition="", rep=rep,
                 seed=a.seed + rep - 1,
                 make=lambda rep=rep: setting(a, make_schedule(a.scenario, a.seed + rep - 1)))
            for rep, k in order]
    plan = dict(controllers=ctrls, scenario=a.scenario, runs=a.runs, seed=a.seed,
                order=[[rep, k] for rep, k in order])
    execute(a, plan, jobs)


def replay(a):
    spec = json.load(open(a.spec))
    jobs = [dict(run_id=j["run_id"], controller=j["controller"], condition=j["condition"],
                 rep=j.get("rep", 0), seed=j["schedule"]["seed"],
                 make=lambda j=j: setting(a, j["schedule"])) for j in spec["jobs"]]
    plan = dict(controllers=sorted({j["controller"] for j in jobs}), scenario="replay",
                spec=os.path.abspath(a.spec),
                spec_sha256=hashlib.sha256(open(a.spec, "rb").read()).hexdigest(),
                runs=len(jobs), order=[j["run_id"] for j in jobs])
    execute(a, plan, jobs)


def execute(a, plan, jobs):
    from experiments.traffic import schedule_sha256
    os.makedirs(a.out, exist_ok=True)
    plan.update(topo="fattree", queue_pkts=a.queue, mbps=a.mbps,
                started=time.strftime("%Y-%m-%dT%H:%M:%S%z"), host=os.uname().nodename,
                kernel=os.uname().release, argv=sys.argv, cost_models=a.cost_models,
                boot_id=open("/proc/sys/kernel/random/boot_id").read().strip())
    pp = os.path.join(a.out, "plan.json")
    if not os.path.exists(pp):
        json.dump(plan, open(pp, "w"), indent=1)
    index = os.path.join(a.out, "trials.csv")
    for i, j in enumerate(jobs, 1):
        rd = os.path.join(a.out, "runs", j["run_id"])
        if os.path.exists(os.path.join(rd, "run_summary.json")):
            print("[%d/%d] %s exists, skipping" % (i, len(jobs), j["run_id"]), flush=True)
            continue
        if os.path.exists(rd):
            shutil.rmtree(rd)
        os.makedirs(rd)
        sched = j["make"]()
        sched["sha256"] = schedule_sha256(sched)
        json.dump(sched, open(os.path.join(rd, "schedule.json"), "w"), indent=1)
        cmd = [os.path.join(REPO, "scripts", "userns.sh"), sys.executable,
               os.path.abspath(__file__), "run", "--run-dir", rd, "--controller", j["controller"],
               "--queue", str(a.queue), "--mbps", str(a.mbps)] + \
            (["--cost-models", a.cost_models] if a.cost_models else [])
        t = time.time()
        print("[%d/%d] %s seed %d ..." % (i, len(jobs), j["run_id"], j["seed"]), end=" ", flush=True)
        with open(os.path.join(rd, "run.log"), "w") as log:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=REPO).returncode
        status = "ok" if rc == 0 else "FAILED rc=%d (see %s/run.log)" % (rc, rd)
        if rc == 0:
            try:
                postprocess(rd)
            except Exception as exc:
                status = "POSTPROCESS FAILED: %s" % exc
        print("%s, %.0f s" % (status, time.time() - t), flush=True)
        new = not os.path.exists(index)
        with open(index, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["seq", "run_id", "condition", "rep", "seed", "status", "seconds",
                            "controller"])
            w.writerow([i, j["run_id"], j["condition"], j["rep"], j["seed"], status,
                        "%.1f" % (time.time() - t), j["controller"]])
    subprocess.run([VENV_PY, os.path.join(REPO, "experiments", "ftmetrics.py"), "collect", a.out],
                   check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    for name in ("run", "campaign", "replay"):
        p = sub.add_parser(name)
        p.add_argument("--controller", default="ecmp")
        p.add_argument("--queue", type=int, default=200)
        p.add_argument("--mbps", type=float, default=100.0)
        p.add_argument("--cost-models", default="")
        if name == "run":
            p.add_argument("--run-dir", required=True)
        else:
            p.add_argument("--out", required=True)
            p.add_argument("--sysctl", default="")
            p.add_argument("--spine-delays", default="")
        if name == "campaign":
            p.add_argument("--scenario", required=True)
            p.add_argument("--controllers", required=True)
            p.add_argument("--runs", type=int, default=10)
            p.add_argument("--seed", type=int, default=1)
        if name == "replay":
            p.add_argument("--spec", required=True)
    a = ap.parse_args()
    {"run": run, "campaign": campaign, "replay": replay}[a.mode](a)


if __name__ == "__main__":
    main()
