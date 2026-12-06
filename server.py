#!/usr/bin/env python3
"""Serve archive-export.html as https://100bcards.com for same-origin export."""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "archive-export.html"
CERT_DIR = ROOT / "certs"

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass


def local_addresses() -> list[str]:
    addresses = {"127.0.0.1", "localhost"}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            addresses.add(sock.getsockname()[0])
    except OSError:
        pass
    try:
        addresses.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None))
    except OSError:
        pass
    return sorted(addresses, key=lambda value: (":" in value, value))


def is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def find_openssl() -> str:
    found = shutil.which("openssl")
    if found:
        return found
    candidates = [
        Path(sys.executable).parent / "Library" / "bin" / "openssl.exe",
        Path(sys.executable).parent / "openssl.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    raise RuntimeError("??? openssl ?????? OpenSSL ?? openssl ?? PATH")


def generate_certificates(cert_dir: Path) -> tuple[Path, Path, Path]:
    cert_dir.mkdir(parents=True, exist_ok=True)
    ca_cert = cert_dir / "ca.crt"
    ca_key = cert_dir / "ca.key"
    server_cert = cert_dir / "server.crt"
    server_key = cert_dir / "server.key"
    ca_der = cert_dir / "ca.der"
    server_der = cert_dir / "server.der"

    files = (ca_cert, ca_key, server_cert, server_key, ca_der, server_der)
    if all(path.exists() for path in files):
        return ca_cert, server_cert, server_key

    addresses = local_addresses()
    dns_names = ["100bcards.com", "www.100bcards.com", "localhost"]
    dns_names.extend(value for value in addresses if not is_ip(value) and value != "localhost")
    ip_names = [value for value in addresses if is_ip(value)] or ["127.0.0.1"]

    _generate_with_openssl(find_openssl(), cert_dir, dns_names, ip_names)
    return ca_cert, server_cert, server_key


def _generate_with_openssl(openssl: str, cert_dir: Path, dns_names: list[str], ip_names: list[str]) -> None:
    ca_key = cert_dir / "ca.key"
    ca_cert = cert_dir / "ca.crt"
    server_key = cert_dir / "server.key"
    server_cert = cert_dir / "server.crt"
    ca_der = cert_dir / "ca.der"
    server_der = cert_dir / "server.der"
    san = ",".join([*[f"DNS:{name}" for name in dict.fromkeys(dns_names)], *[f"IP:{ip}" for ip in dict.fromkeys(ip_names)]])

    def run(args: list[str]) -> None:
        result = subprocess.run([openssl, *args], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            message = result.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"openssl ?????{message}")

    run(["genrsa", "-out", str(ca_key), "3072"])
    with tempfile.TemporaryDirectory(prefix="100bcards-openssl-") as temp:
        temp_dir = Path(temp)
        config = temp_dir / "openssl.cnf"
        csr = temp_dir / "server.csr"
        config.write_text(
            "[req]\n"
            "distinguished_name = dn\n"
            "prompt = no\n"
            "[dn]\n"
            "CN = 100bcards local transfer CA\n"
            "[ca_ext]\n"
            "basicConstraints = critical,CA:TRUE,pathlen:0\n"
            "keyUsage = critical,digitalSignature,keyCertSign,cRLSign\n",
            encoding="ascii",
        )
        run(["req", "-x509", "-new", "-key", str(ca_key), "-sha256", "-days", "825", "-config", str(config), "-extensions", "ca_ext", "-out", str(ca_cert)])
        run(["genrsa", "-out", str(server_key), "3072"])
        ext = temp_dir / "server.ext"
        ext.write_text(
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\n"
            f"subjectAltName={san}\n",
            encoding="ascii",
        )
        run(["req", "-new", "-key", str(server_key), "-config", str(config), "-subj", "/CN=100bcards.local/O=100bcards archive transfer", "-out", str(csr)])
        run(["x509", "-req", "-in", str(csr), "-CA", str(ca_cert), "-CAkey", str(ca_key), "-CAcreateserial", "-sha256", "-days", "825", "-extfile", str(ext), "-out", str(server_cert)])
    run(["x509", "-in", str(ca_cert), "-outform", "DER", "-out", str(ca_der)])
    run(["x509", "-in", str(server_cert), "-outform", "DER", "-out", str(server_der)])


class Handler(BaseHTTPRequestHandler):
    server_version = "100bcardsArchiveGuide/2.0"

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[{self.log_date_time_string()}] {self.address_string()} {fmt % args}")

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status.value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in {"/", "/index.html", "/archive-export.html", "/local-export.html"}:
            self._send(HTTPStatus.OK, PAGE.read_bytes(), "text/html; charset=utf-8")
            return
        if path in {"/certs/ca.crt", "/ca.crt"}:
            cert = CERT_DIR / "ca.crt"
            if cert.exists():
                self._send(HTTPStatus.OK, cert.read_bytes(), "application/x-x509-ca-cert")
                return
        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain; charset=utf-8")


def main(argv: list[str] | None = None) -> int:
    global CERT_DIR
    parser = argparse.ArgumentParser(description="让 https://100bcards.com 指向本机，读取浏览器 localStorage。")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=443, help="必须保持 443，才能和原站同源")
    parser.add_argument("--cert-dir", type=Path, default=CERT_DIR)
    args = parser.parse_args(argv)

    CERT_DIR = args.cert_dir.resolve()
    ca_cert, server_cert, server_key = generate_certificates(CERT_DIR)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(server_cert, server_key)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    server.socket = context.wrap_socket(server.socket, server_side=True)

    print("100bcards 同源存档导出服务已启动。")
    print()
    print("请按以下顺序操作：")
    print()
    print("1. 修改 hosts（用管理员权限编辑）")
    print("   文件：C:\\Windows\\System32\\drivers\\etc\\hosts")
    print("   添加：")
    print("     127.0.0.1 100bcards.com")
    print("     127.0.0.1 www.100bcards.com")
    print()
    print("2. 如果出现证书警告，请信任。")
    print()
    print("3. 在 Edge 打开或刷新：")
    print("   https://100bcards.com/archive-export.html")
    print()
    print("页面显示“导出 https://100bcards.com 的 JSON”后，即可读取 localStorage。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
