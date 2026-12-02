"""Verified IPv4 TCP reachability scanner used by coding-repair examples."""
import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional


def parse_network(cidr: str) -> ipaddress.IPv4Network:
    """Parse a CIDR string and reject malformed or non-IPv4 networks."""
    try:
        network = ipaddress.ip_network(cidr, strict=False)
    except ValueError as exc:
        raise ValueError("invalid CIDR network") from exc
    if not isinstance(network, ipaddress.IPv4Network):
        raise ValueError("only IPv4 networks are supported")
    return network


def validate_port(port: int) -> int:
    """Return a valid TCP port or raise ValueError."""
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("port must be an integer from 1 to 65535")
    return port


def check_host(host: str, port: int, timeout: float = 2.0) -> Optional[str]:
    """Return host only if a TCP connection succeeds."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return host
    except OSError:
        return None


def scan_subnet(cidr: str, port: int) -> List[str]:
    """Check every usable IPv4 host using exactly 20 worker threads."""
    network = parse_network(cidr)
    validate_port(port)
    hosts = (str(host) for host in network.hosts())
    with ThreadPoolExecutor(max_workers=20) as executor:
        return [result for result in executor.map(
            lambda host: check_host(host, port, 2.0), hosts
        ) if result is not None]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Check TCP reachability across an IPv4 subnet"
    )
    parser.add_argument("cidr", help="IPv4 subnet, for example 192.168.1.0/24")
    parser.add_argument("port", type=int, help="TCP port from 1 to 65535")
    args = parser.parse_args()

    try:
        for host in scan_subnet(args.cidr, args.port):
            print(host)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
