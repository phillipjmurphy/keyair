"""Elgato Key Light discovery records and wire values."""
from dataclasses import dataclass
import ipaddress
import re


@dataclass(frozen=True)
class Light:
    name: str
    host: str
    address: str
    port: int


def discovered_lights(output: bytes) -> list[Light]:
    """Parse avahi-browse -rptk. A service can appear on several interfaces."""
    devices = {}
    for record in output.splitlines():
        parts = record.split(b";", 9)
        if len(parts) != 10 or parts[0] != b"=" or parts[4:6] != [b"_elg._tcp", b"local"]:
            continue
        try:
            host = parts[6].decode("ascii").lower().rstrip(".")
            address = ipaddress.ip_address(parts[7].decode("ascii"))
            port = int(parts[8])
            # Only local unicast destinations advertised by Key Light devices.
            if (not host.endswith(".local") or not 0 < port <= 65535 or
                    not address.is_private or address.is_loopback or address.is_unspecified or
                    address.is_multicast or address.is_reserved or
                    b"md=Elgato Key Light" not in parts[9]):
                continue
            name = re.sub(rb"\\(\d{3})", lambda m: bytes([int(m[1])]), parts[3]).decode()
            if not name.isprintable() or "<" in name or len(name) > 128:
                continue
            ip = str(address)
            if address.version == 6 and address.is_link_local:
                ip += "%" + parts[1].decode("ascii")
            key = (host, port)
            if key not in devices or (address.version == 4 and ":" in devices[key].address):
                devices[key] = Light(name, host, ip, port)
        except (UnicodeError, ValueError):
            continue
    return sorted(devices.values(), key=lambda d: (d.name.casefold(), d.host, d.port))


def read_state(body: dict) -> dict:
    lights = body.get("lights")
    if not isinstance(lights, list) or len(lights) != 1 or not isinstance(lights[0], dict):
        raise ValueError("Unexpected light response")
    state = {}
    for key, low, high in (("on", 0, 1), ("brightness", 0, 100), ("temperature", 143, 344)):
        value = lights[0].get(key)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Invalid {key} in light response")
        state[key] = value
    return state


def to_mired(kelvin: int) -> int:
    return min(344, max(143, round(1_000_000 / kelvin)))


def to_kelvin(mired: int) -> int:
    return round(1_000_000 / mired / 100) * 100
