#!/usr/bin/env python3
"""Synchronous training rounds over persistent TCP connections (Chunk 8).

One process per role, stdlib only (runs inside the Mininet hosts):

  recv   on the receiving host: accepts ONE connection on --port; for every
         round reads a 12-byte header (round u32, nbytes u64) and then nbytes,
         answers with the 4-byte round number once all bytes are in, and logs
         per round: t_hdr (header received), t_first, t_last (last byte), and
         a byte time series (cumulative bytes every >= 50 ms).
  send   on the sending host: binds --sport (fixed 5-tuple, so the ECMP hash
         and the controller see one long-lived flow), connects to the
         receiver, registers with the coordinator over a UNIX socket (a path
         in the run directory: UNIX sockets cross network namespaces), and for
         every "go <round> <nbytes>" sends the header and the bytes, waits for
         the receiver's answer and reports "done <round> <t>".
  coord  in the runner's namespace: waits for --n senders, then from --t0 runs
         rounds while time < t0 + duration: sends "go" to every sender, waits
         until all report done, sleeps --gap (compute), next round. Logs each
         round's t_start (time of the go) and t_done (last report).

Round completion time (analysis) = max over flows of the receiver's t_last -
the coordinator's t_start (all namespaces share one clock).
"""

import argparse
import csv
import os
import socket
import struct
import sys
import time

HDR = struct.Struct("!IQ")
CHUNK = 1 << 20


def recv_exact(sock, n):
    buf = bytearray(n)
    view, got = memoryview(buf), 0
    while got < n:
        k = sock.recv_into(view[got:], n - got)
        if k == 0:
            raise EOFError
        got += k
    return bytes(buf)


def do_recv(a):
    ls = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("0.0.0.0", a.port))
    ls.listen(1)
    conn, _ = ls.accept()
    rounds = open(a.out, "w", newline="")
    rw = csv.writer(rounds)
    rw.writerow(["round", "nbytes", "t_hdr", "t_first", "t_last"])
    ts = open(a.series, "w", newline="")
    tw = csv.writer(ts)
    tw.writerow(["t", "bytes"])
    total, t_mark = 0, 0.0
    buf = bytearray(CHUNK)
    view = memoryview(buf)
    try:
        while True:
            try:
                rnd, n = HDR.unpack(recv_exact(conn, HDR.size))
            except EOFError:
                break
            t_hdr = time.time()
            left, t_first = n, None
            while left:
                k = conn.recv_into(view, min(left, CHUNK))
                if k == 0:
                    raise EOFError("connection closed mid-round")
                now = time.time()
                if t_first is None:
                    t_first = now
                left -= k
                total += k
                if now - t_mark >= 0.05:
                    tw.writerow(["%.6f" % now, total])
                    t_mark = now
            t_last = time.time()
            tw.writerow(["%.6f" % t_last, total])
            conn.sendall(struct.pack("!I", rnd))
            rw.writerow([rnd, n, "%.6f" % t_hdr, "%.6f" % (t_first or t_hdr), "%.6f" % t_last])
            rounds.flush()
    finally:
        rounds.close()
        ts.close()
        conn.close()


def do_send(a):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", a.sport))
    for _ in range(100):
        try:
            s.connect((a.dst, a.port))
            break
        except OSError:
            time.sleep(0.1)
    else:
        sys.exit("cannot connect to %s:%d" % (a.dst, a.port))
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    for _ in range(100):
        try:
            c.connect(a.coord)
            break
        except OSError:
            time.sleep(0.1)
    else:
        sys.exit("cannot reach coordinator %s" % a.coord)
    cf = c.makefile("rw")
    cf.write("ready %s\n" % a.flow)
    cf.flush()
    zeros = memoryview(bytes(CHUNK))
    for line in cf:
        parts = line.split()
        if not parts or parts[0] == "stop":
            break
        rnd, n = int(parts[1]), int(parts[2])
        s.sendall(HDR.pack(rnd, n))
        left = n
        while left:
            k = min(left, CHUNK)
            s.sendall(zeros[:k])
            left -= k
        ack = struct.unpack("!I", recv_exact(s, 4))[0]
        cf.write("done %d %.6f\n" % (ack, time.time()))
        cf.flush()
    s.close()


def do_coord(a):
    if os.path.exists(a.sock):
        os.remove(a.sock)
    ls = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    ls.bind(a.sock)
    ls.listen(a.n)
    ls.settimeout(60)
    peers = []
    while len(peers) < a.n:
        conn, _ = ls.accept()
        f = conn.makefile("rw")
        hello = f.readline().split()
        peers.append((hello[1], conn, f))
    out = open(a.out, "w", newline="")
    w = csv.writer(out)
    w.writerow(["round", "t_start", "t_done", "nbytes"])
    time.sleep(max(0.0, a.t0 - time.time()))
    t_end, rnd = a.t0 + a.duration, 0
    try:
        while time.time() < t_end:
            rnd += 1
            t_start = time.time()
            for _, _, f in peers:
                f.write("go %d %d\n" % (rnd, a.bytes))
                f.flush()
            done = 0.0
            for name, conn, f in peers:
                conn.settimeout(max(1.0, t_end + a.grace - time.time()))
                try:
                    parts = f.readline().split()
                except socket.timeout:
                    parts = []
                if len(parts) != 3 or int(parts[1]) != rnd:
                    w.writerow([rnd, "%.6f" % t_start, "", a.bytes])
                    raise SystemExit("round %d: no completion from %s by the deadline"
                                     % (rnd, name))
                done = max(done, float(parts[2]))
            w.writerow([rnd, "%.6f" % t_start, "%.6f" % done, a.bytes])
            out.flush()
            time.sleep(a.gap)
    finally:
        for _, conn, f in peers:
            try:
                f.write("stop\n")
                f.flush()
                conn.close()
            except OSError:
                pass
        out.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("recv")
    r.add_argument("--port", type=int, required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--series", required=True)
    s = sub.add_parser("send")
    s.add_argument("--dst", required=True)
    s.add_argument("--port", type=int, required=True)
    s.add_argument("--sport", type=int, required=True)
    s.add_argument("--coord", required=True)
    s.add_argument("--flow", required=True)
    c = sub.add_parser("coord")
    c.add_argument("--sock", required=True)
    c.add_argument("--n", type=int, required=True)
    c.add_argument("--t0", type=float, required=True)
    c.add_argument("--duration", type=float, required=True)
    c.add_argument("--gap", type=float, required=True)
    c.add_argument("--bytes", type=int, required=True)
    c.add_argument("--grace", type=float, default=20.0,
                   help="a round still running this long after the end aborts the run")
    c.add_argument("--out", required=True)
    a = ap.parse_args()
    {"recv": do_recv, "send": do_send, "coord": do_coord}[a.mode](a)


if __name__ == "__main__":
    main()
