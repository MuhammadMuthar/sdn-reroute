#!/usr/bin/env python3
"""k=4 fat-tree for Chunk 8 (numbering and paths: topologies/ftlayout.py).

Link shaping as in topologies/leafspine.py: every edge and aggregation egress
port is an HTB class at `mbps` with a pfifo of `queue` packets; core egress
ports carry netem delay only (core k: delay d_k), so delay and shaping never
share an interface. Host NICs get the 10 us netem (TSQ fix).

ARP: unlike the leaf-spine (static ARP), hosts resolve with real ARP requests;
the edges send them to the controller, which answers (controllers/fabric.py,
proxy ARP). No switch floods anything (fail-mode secure, no flood rules), so
the fat-tree's loops carry no broadcast storm.

`python3 topologies/fattree.py --cli` (inside scripts/userns.sh, controller on
6653 with FABRIC_TOPO=fattree) gives an interactive network.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mininet.link import Link  # noqa: E402
from mininet.net import Mininet  # noqa: E402
from mininet.node import OVSSwitch, RemoteController  # noqa: E402
from mininet.topo import Topo  # noqa: E402

from topologies.ftlayout import DEFAULT_CORE_DELAY_MS, N_CORES, N_PODS, layout  # noqa: E402
from topologies.leafspine import (HOST_EGRESS_NETEM, delay_cmds,  # noqa: E402
                                  disable_offloads, shape_cmds)


class FatTreeTopo(Topo):
    def build(self):
        lay = layout()
        edges = {}
        for e, d in lay["leaf_dpid"].items():
            p, j = (e - 1) // 2 + 1, (e - 1) % 2 + 1
            edges[(p, j)] = self.addSwitch("e%d%d" % (p, j), dpid="%016x" % d)
        aggs = {(p, i): self.addSwitch("a%d%d" % (p, i), dpid="%016x" % d)
                for (p, i), d in lay["agg_dpid"].items()}
        cores = {k: self.addSwitch("c%d" % k, dpid="%016x" % d)
                 for k, d in lay["spine_dpid"].items()}
        for p in range(1, N_PODS + 1):
            for j in (1, 2):
                for i in (1, 2):
                    self.addLink(edges[(p, j)], aggs[(p, i)], port1=i, port2=j,
                                 intfName1="e%d%d-a%d%d" % (p, j, p, i),
                                 intfName2="a%d%d-e%d%d" % (p, i, p, j))
            for i in (1, 2):
                for c in (1, 2):
                    k = 2 * (i - 1) + c
                    self.addLink(aggs[(p, i)], cores[k], port1=2 + c, port2=p,
                                 intfName1="a%d%d-c%d" % (p, i, k),
                                 intfName2="c%d-a%d%d" % (k, p, i))
        for h in lay["hosts"]:
            node = self.addHost(h["name"], ip=h["ip"] + "/24", mac=h["mac"])
            self.addLink(node, edges[(h["pod"], h["edge_j"])], port1=0, port2=h["port"],
                         intfName1="%s-eth0" % h["name"],
                         intfName2="e%d%d-%s" % (h["pod"], h["edge_j"], h["name"]))


def configure_links(net, mbps, queue, core_delay_ms, netem_limit):
    ran = []
    for sw in net.switches:
        for intf in sw.intfList():
            name = intf.name
            if name == "lo":
                continue
            if name.startswith(("e", "a")):          # edge / aggregation egress
                cmds = shape_cmds(name, mbps, queue)
            else:                                    # core egress: delay only
                k = int(name[1:name.index("-")])
                cmds = delay_cmds(name, core_delay_ms[k - 1], netem_limit)
            for c in cmds:
                out = sw.cmd(c + " 2>&1")
                if out.strip() and " del " not in c:
                    raise RuntimeError("%s -> %s" % (c, out.strip()))
                ran.append(c)
    return ran


def degrade_cmd(intf, mbps):
    """New HTB rate on a shaped egress port (the mid-run link degrade)."""
    q = " quantum 200000" if mbps * 1e6 / 8 / 10 > 200000 else ""
    return ("tc class change dev %s parent 5: classid 5:1 htb rate %gmbit burst 15k "
            "cburst 15k%s" % (intf, mbps, q))


def build_net(controller_port=6653):
    switch = (lambda name, **kw: OVSSwitch(name, protocols="OpenFlow13",
                                           failMode="secure", **kw))
    net = Mininet(topo=FatTreeTopo(), link=Link, switch=switch, controller=None,
                  autoSetMacs=False, waitConnected=True)
    net.addController("c0", controller=RemoteController, ip="127.0.0.1",
                      port=controller_port)
    return net


def start_net(net, mbps=100, queue=200, core_delay_ms=DEFAULT_CORE_DELAY_MS):
    net.start()
    disable_offloads(net)
    tc = configure_links(net, mbps=mbps, queue=queue, core_delay_ms=core_delay_ms,
                         netem_limit=max(100, int(round(10 * mbps))))
    for h in net.hosts:
        c = "tc qdisc replace dev %s-eth0 root %s" % (h.name, HOST_EGRESS_NETEM)
        out = h.cmd(c + " 2>&1")
        if out.strip():
            raise RuntimeError("%s -> %s" % (c, out.strip()))
        tc.append("%s: %s" % (h.name, c))
        h.cmd("sysctl -qw net.ipv6.conf.all.disable_ipv6=1")
    return tc                  # no staticArp: ARP goes to the controller


def main():
    from mininet.cli import CLI
    from mininet.log import setLogLevel
    ap = argparse.ArgumentParser()
    ap.add_argument("--cli", action="store_true")
    a = ap.parse_args()
    setLogLevel("info")
    net = build_net()
    try:
        start_net(net)
        if a.cli:
            CLI(net)
    finally:
        net.stop()


if __name__ == "__main__":
    main()
