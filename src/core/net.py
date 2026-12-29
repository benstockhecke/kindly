"""
Every request kindly sends to the internet (test of 2026-12-07, SEC-SSRF-01, SEC-SSRF-02, AST-05).

``client()`` is an ``httpx.Client`` whose transport resolves the name itself, refuses every address that is
not public (private networks, loopback, link-local, reserved, multicast, IPv4 inside IPv6) and then connects
to exactly the address it checked: a name that resolves differently a moment later ("DNS rebinding") cannot
lead into the internal network. TLS still checks the certificate against the name.

Worker and assistant reach the internet; behind them are the database, the web process and, in the lab, other
machines. The code of a source or a page fetched by the researcher must never be a way there.
``tests/test_architecture.py`` refuses ``httpx.Client(`` and ``httpx.get(`` outside this module.
"""

from __future__ import annotations

import ipaddress
import socket

import httpx


class Blocked(httpx.ConnectError):
    """The address is not public."""


def public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


def resolve(host: str, port: int) -> str:
    """The first address of ``host``; Blocked if any of its addresses is not public."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise httpx.ConnectError(f"cannot resolve {host}") from exc
    addresses = [info[4][0] for info in infos]
    if not addresses or not all(public(a) for a in addresses):
        raise Blocked(f"{host} is not a public address")
    return addresses[0]


class PublicOnly(httpx.HTTPTransport):
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        port = request.url.port or (443 if request.url.scheme == "https" else 80)
        address = resolve(host, port)
        if address == host:
            return super().handle_request(request)
        # Only the copy that goes on the wire carries the address. The request itself keeps its name: the client
        # files the response's cookies under the request's URL and resolves redirects against it. Changing it in
        # place filed fddb's session cookie under the address, so it was never sent back (request, 2026-12-16: fddb
        # failed from 2026-12-08, the day this transport came).
        headers = httpx.Headers(request.headers)
        headers.setdefault("Host", request.url.netloc.decode("ascii"))
        wire = httpx.Request(
            request.method,
            request.url.copy_with(host=address),
            headers=headers,
            stream=request.stream,
            extensions={**request.extensions, "sni_hostname": host},
        )
        return super().handle_request(wire)


def client(*, transport: httpx.BaseTransport | None = None, follow_redirects: bool = False, **kwargs) -> httpx.Client:
    """An httpx client for the internet. ``transport``: only tests pass one (a MockTransport). Redirects are
    not followed unless asked for; each hop goes through the same check."""
    return httpx.Client(transport=transport or PublicOnly(), follow_redirects=follow_redirects, **kwargs)
