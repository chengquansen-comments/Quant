"""Run five synthetic slots against the installed urllib using only loopback."""
from contextlib import closing
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch
import errno
import json
import os
import socket
import ssl
import sys
import unittest
import urllib.request

from tools.researchops import btc_spot as base
import tools.researchops as researchops

def load_module(path, name):
    spec = spec_from_file_location("tools.researchops." + name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class ShortLocalOpener:
    def __init__(self, *handlers):
        self.delegate = urllib.request.build_opener(urllib.request.ProxyHandler({}), *handlers)

    def open(self, request, *, timeout):
        assert request.host.startswith("127.0.0.1:")
        return self.delegate.open(request, timeout=min(timeout, .25))

def guarded_socket_factory(original):
    def guarded(address, *args, **kwargs):
        assert address[0] == "127.0.0.1", "non-loopback access blocked"
        return original(address, *args, **kwargs)
    return guarded

def replay(module, structured):
    midnight = module.date_ms(date(2026, 12, 9))
    slots = [0, 1, 4, 8, 12]
    expected = ["tls_handshake", "tcp_connect", "tls_setup", "tcp_connect", "tls_setup"]
    with TemporaryDirectory(prefix="fh-btc-slot-replay-") as temp, closing(socket.socket()) as listener:
        root = Path(temp)
        listener.bind(("127.0.0.1", 0))
        listener.listen(5)
        listener.settimeout(.05)
        release = Event()
        accepted = []
        def hold_tls():
            while not release.is_set():
                try:
                    conn, _ = listener.accept()
                except TimeoutError:
                    continue
                accepted.append(conn)
            for conn in accepted:
                conn.close()
        worker = Thread(target=hold_tls, daemon=True)
        worker.start()
        root.joinpath(module.GRANT).write_text(json.dumps(
            dict(scope=module.SCOPE, granted_at_ms=midnight-1)), encoding="utf-8")
        def missing_tcp(sock, address):
            assert address[0] == "127.0.0.1"
            raise OSError(errno.ENOENT, os.strerror(errno.ENOENT))
        def missing_tls(cls, *args, **kwargs):
            raise OSError(errno.ENOENT, os.strerror(errno.ENOENT))
        try:
            with patch.object(module, "ENDPOINT", f"https://127.0.0.1:{listener.getsockname()[1]}/api/v3/klines"), \
                    patch.object(module, "build_opener", ShortLocalOpener), \
                    patch.object(socket, "create_connection", guarded_socket_factory(socket.create_connection)):
                for slot, wanted in zip(slots, expected):
                    now = midnight + slot*60_000 + 2000
                    with patch.object(module, "now_ms", return_value=now):
                        if wanted == "tcp_connect":
                            with patch.object(socket.socket, "connect", missing_tcp):
                                result = module.collect(root)
                        elif wanted == "tls_setup":
                            with patch.object(ssl.SSLSocket, "_create", classmethod(missing_tls)):
                                result = module.collect(root)
                        else:
                            result = module.collect(root)
                        assert result["status"] == "failed", result
                        reason = result["reason"]
                        if structured:
                            details = json.loads(reason)
                            assert details["stage"] == wanted and details["proxy_tunnel_configured"] is False, details
                            assert details["errno"] in (None, errno.ENOENT)
                        elif slot == 0:
                            assert "handshake operation timed out" in reason.lower(), reason
                        else:
                            assert reason == "URLError: <urlopen error [Errno 2] No such file or directory>", reason
                        duplicate = module.collect(root)
                        assert duplicate["status"] == "duplicate_slot"
                        print(("candidate" if structured else "original"), slot, wanted, reason)
            with closing(module.read_db(root)) as db:
                assert db.execute("select count(*) from request where status='failed' and raw is null and received_ms is null").fetchone()[0] == 5
                assert db.execute("select count(*) from bar").fetchone()[0] == 0
            view = module.snapshot(root, midnight+13*60_000)
            assert view["charged_slots_today"] == view["requests_today"] == 5
        finally:
            release.set()
            worker.join(timeout=1)
            assert not worker.is_alive()

def replay_proxy(candidate, connect_ok):
    midnight = candidate.date_ms(date(2026, 12, 9))
    with TemporaryDirectory(prefix="fh-btc-proxy-replay-") as temp, closing(socket.socket()) as listener:
        root = Path(temp)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(2)
        proxy_address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        release = Event()
        observed = []
        def proxy_tunnel():
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(1)
                request = b""
                while b"\r\n\r\n" not in request and len(request) < 4096:
                    packet = conn.recv(1024)
                    if not packet:
                        break
                    request += packet
                observed.append(request.startswith(b"CONNECT "))
                if connect_ok:
                    conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                else:
                    conn.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                release.wait(1)
        worker = Thread(target=proxy_tunnel, daemon=True)
        worker.start()
        root.joinpath(candidate.GRANT).write_text(json.dumps(
            dict(scope=candidate.SCOPE, granted_at_ms=midnight-1)), encoding="utf-8")
        def local_proxy(*handlers):
            opener = ShortLocalOpener(*handlers)
            opener.delegate = urllib.request.build_opener(
                urllib.request.ProxyHandler({"https": proxy_address}), *handlers)
            return opener
        try:
            with patch.object(candidate, "ENDPOINT", "https://127.0.0.1:443/api/v3/klines"), \
                    patch.object(candidate, "build_opener", local_proxy), \
                    patch.object(urllib.request, "proxy_bypass", return_value=False), \
                    patch.object(socket, "create_connection", guarded_socket_factory(socket.create_connection)), \
                    patch.object(candidate, "now_ms", return_value=midnight+2000):
                result = candidate.collect(root)
                details = json.loads(result["reason"])
                assert result["status"] == "failed" and observed == [True], result
                expected = "tls_handshake" if connect_ok else "proxy_connect"
                assert details["stage"] == expected and details["proxy_tunnel_configured"] is True, details
                print("candidate via loopback CONNECT", 200 if connect_ok else 502, result["reason"])
        finally:
            release.set()
            worker.join(timeout=1)
            assert not worker.is_alive()



def check_redaction(candidate):
    error = urllib.error.URLError(FileNotFoundError(errno.ENOENT, "sensitive message", "sensitive path"))
    error.btc_stage, error.btc_proxy_tunnel_configured = "open", True
    details = json.loads(candidate.transport_failure_note(error))
    assert set(details) == {"stage", "cause", "errno", "winerror", "proxy_tunnel_configured"}
    assert details["errno"] == errno.ENOENT and details["proxy_tunnel_configured"]
    assert "sensitive" not in json.dumps(details)

if __name__ == "__main__":
    candidate = load_module(sys.argv[1], "btc_spot_candidate")
    original = load_module(sys.argv[2], "btc_spot_original") if len(sys.argv) > 2 else base
    replay(original, False)
    replay(candidate, True)
    replay_proxy(candidate, connect_ok=False)
    replay_proxy(candidate, connect_ok=True)
    check_redaction(candidate)
    print("two five-slot replays, duplicate-slot checks and redaction passed")
    researchops.btc_spot = candidate
    sys.modules["tools.researchops.btc_spot"] = candidate
    suite = unittest.defaultTestLoader.loadTestsFromName("tools.researchops.test_btc_spot")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful():
        sys.exit(1)
