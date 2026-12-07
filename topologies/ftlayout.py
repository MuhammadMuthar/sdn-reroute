"""Numbering of the k=4 fat-tree (Chunk 8), shared by topologies/fattree.py and
the controllers (which run in the venv, without Mininet). Plain data only.

    pod p = 1..4: edges e<p>1, e<p>2; aggregations a<p>1, a<p>2
    cores c1..c4: core k hangs off aggregation i = (k+1)//2 of every pod
    hosts: 2 per edge, h<n> with n = (p-1)*4 + (j-1)*2 + h  (h = 1, 2)

Ports
  edge e<p><j>:  1, 2 = up to a<p>1, a<p>2;  3, 4 = its hosts
  agg  a<p><i>:  1, 2 = down to e<p>1, e<p>2;  3, 4 = up to cores 2i-1, 2i
  core c<k>:     p = down to pod p (its aggregation (k+1)//2)

Paths. An inter-pod flow has 4 paths, one per core k. The ingress edge pushes
VLAN k and sends the packet up to aggregation (k+1)//2; aggregations forward
up by VLAN and down by destination MAC; cores by destination MAC; the egress
edge pops the tag. So "path k" plays the role "spine k" plays in the
leaf-spine, and a reroute is one flow-mod on the ingress edge. An intra-pod
flow uses only aggregation (k+1)//2 (paths 1/2 and 3/4 coincide).

Shaped links are the egress ports of edges and aggregations (HTB); core
egress ports carry the path delay only (netem), as the spines did.
"""

K = 4
N_PODS = 4
N_CORES = 4
HOSTS_PER_EDGE = 2
# one-way delay at core k's egress ports, ms; the Chunk 7b gap
DEFAULT_CORE_DELAY_MS = (1, 1, 20, 50)


def host_ip(n):
    return "10.0.0.%d" % n


def host_mac(n):
    return "00:00:00:00:00:%02x" % n


def edge_id(p, j):
    """Global edge number 1..8 (plays the role of the leaf number)."""
    return (p - 1) * 2 + j


def edge_pj(e):
    return (e - 1) // 2 + 1, (e - 1) % 2 + 1


def agg_of_path(k):
    return (k + 1) // 2


def agg_up_port(k):
    """Port of aggregation (k+1)//2 that leads to core k."""
    return 3 + (k - 1) % 2


def layout():
    hosts = []
    for p in range(1, N_PODS + 1):
        for j in (1, 2):
            for h in range(1, HOSTS_PER_EDGE + 1):
                n = (p - 1) * 4 + (j - 1) * 2 + h
                hosts.append(dict(name="h%d" % n, ip=host_ip(n), mac=host_mac(n),
                                  pod=p, edge_j=j, leaf=edge_id(p, j), port=2 + h))
    return dict(
        topo="fattree", n_spines=N_CORES, n_pods=N_PODS, hosts=hosts,
        leaf_dpid={edge_id(p, j): 0x1000 + 0x10 * p + j
                   for p in range(1, N_PODS + 1) for j in (1, 2)},
        agg_dpid={(p, i): 0x2000 + 0x10 * p + i
                  for p in range(1, N_PODS + 1) for i in (1, 2)},
        spine_dpid={k: 0x3000 + k for k in range(1, N_CORES + 1)},
    )


def path_links(lay, src_edge, dst_edge, k):
    """Shaped egress ports (dpid, port) of path k from src_edge to dst_edge."""
    if src_edge == dst_edge:
        return []
    (p, _), (q, jd) = edge_pj(src_edge), edge_pj(dst_edge)
    i = agg_of_path(k)
    out = [(lay["leaf_dpid"][src_edge], i)]
    if p == q:
        out.append((lay["agg_dpid"][(p, i)], jd))
    else:
        out += [(lay["agg_dpid"][(p, i)], agg_up_port(k)), (lay["agg_dpid"][(q, i)], jd)]
    return out


def link_name(lay, dpid, port):
    """Interface name of a shaped egress port, e.g. a11-c1 or e11-a11."""
    for e, d in lay["leaf_dpid"].items():
        if d == dpid:
            p, j = edge_pj(e)
            if port <= 2:
                return "e%d%d-a%d%d" % (p, j, p, port)
            return "e%d%d-h%d" % (p, j, (p - 1) * 4 + (j - 1) * 2 + port - 2)
    for (p, i), d in lay["agg_dpid"].items():
        if d == dpid:
            if port <= 2:
                return "a%d%d-e%d%d" % (p, i, p, port)
            return "a%d%d-c%d" % (p, i, 2 * (i - 1) + port - 2)
    raise KeyError((dpid, port))
