"""Small nonblocking HTTP/1.0 client for one numeric private LAN host."""
import errno
import json
import socket
import select

PENDING = tuple(getattr(errno, name, -1) for name in (
    "EAGAIN", "EWOULDBLOCK", "EINPROGRESS", "EALREADY", "ENOTCONN"))
MAX_WIRE = 2048
STATES = ("current", "starting", "overdue", "stopped")


def snapshot(wire, nonce):
    headers, sep, body = wire.partition(b"\r\n\r\n")
    if not sep or headers.split(b"\r\n", 1)[0].split()[1:2] != [b"200"]:
        raise ValueError("HTTP response invalid")
    lengths = [line.split(b":", 1)[1].strip() for line in headers.split(b"\r\n")[1:]
               if line.lower().startswith(b"content-length:")]
    if len(lengths) != 1 or int(lengths[0]) != len(body):
        raise ValueError("HTTP body incomplete")
    row = json.loads(body.decode())
    if (not isinstance(row, dict) or row.get("version") != 1 or
        row.get("simulated") is not True or row.get("mode") != "PAPER" or
        row.get("nonce") != nonce or row.get("state") not in STATES or
        not isinstance(row.get("marker"), str) or not 1 <= len(row["marker"]) <= 20 or
        not isinstance(row.get("run_id"), str) or not 1 <= len(row["run_id"]) <= 20):
        raise ValueError("sample invalid or replayed")
    message = row.get("message", "")
    if (not isinstance(message, str) or len(message) > 24 or
            any(not 32 <= ord(c) <= 126 for c in message)):
        raise ValueError("invalid message")
    return row


class Probe:
    def __init__(self, host, port, nonce):
        self.nonce = nonce
        self.request = ("GET /grid-card.json?nonce=%s HTTP/1.0\r\nHost: %s:%s\r\nConnection: close\r\n\r\n"
                        % (nonce, host, port)).encode()
        self.wire = bytearray()
        self.sent = 0
        self.sock = socket.socket()
        try:
            self.sock.setblocking(False)
            try:
                self.sock.connect((host, port))
            except OSError as exc:
                if exc.args[0] not in PENDING:
                    raise
            self.poller = select.poll()
            self.poller.register(self.sock, select.POLLOUT)
        except Exception:
            self.close()
            raise

    def update(self):
        events = self.poller.poll(0)
        if not events:
            return None
        mask = events[0][1]
        if mask & getattr(select, "POLLERR", 0):
            raise OSError("socket error")
        if self.sent < len(self.request):
            if not mask & select.POLLOUT:
                raise OSError("connection closed")
            try:
                self.sent += self.sock.send(self.request[self.sent:])
            except OSError as exc:
                if exc.args[0] not in PENDING:
                    raise
            if self.sent == len(self.request):
                self.poller.modify(self.sock, select.POLLIN)
            return None
        try:
            part = self.sock.recv(512)
        except OSError as exc:
            if exc.args[0] in PENDING:
                return None
            raise
        if part:
            self.wire.extend(part)
            if len(self.wire) > MAX_WIRE:
                raise ValueError("oversized response")
            return None
        return snapshot(bytes(self.wire), self.nonce)

    def close(self):
        self.sock.close()


def advertised_feed(packet, host):
    # Use only the packet source. Never follow an address supplied in the body.
    prefix = b"GRID-CARD/1 PAPER "
    if not packet.startswith(prefix):
        return None
    raw = packet[len(prefix):]
    if not 1 <= len(raw) <= 5 or not all(48 <= c <= 57 for c in raw):
        return None
    port = int(raw)
    if not 1 <= port <= 65535:
        return None
    # AF_INET recvfrom supplies a numeric dotted IPv4 address.
    if not (host.startswith("10.") or host.startswith("192.168.") or
            (host.startswith("172.") and 16 <= int(host.split(".")[1]) <= 31)):
        return None
    return host, port


class Discovery:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind(("0.0.0.0", 8769))
            self.sock.setblocking(False)
        except Exception:
            self.close()
            raise

    def update(self):
        try:
            packet, source = self.sock.recvfrom(64)
        except OSError as exc:
            if exc.args[0] in PENDING:
                return None
            raise
        return advertised_feed(packet, source[0])

    def close(self):
        self.sock.close()
