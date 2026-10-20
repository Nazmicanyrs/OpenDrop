"""Tests for Zeroconf discovery and device filtering.
"""

import socket
from unittest.mock import MagicMock
from opendrop.models import Device
from opendrop.network.discovery import DiscoveryService, get_local_ip


def test_get_local_ip() -> None:
    ip = get_local_ip()
    assert isinstance(ip, str)
    assert len(ip.split(".")) == 4


def test_discovery_filters_self() -> None:
    local_id = "my-unique-uuid-1234"
    service = DiscoveryService(
        device_id=local_id,
        device_name="MyPC",
        port=52525,
    )

    # Mock Zeroconf and service info for SELF
    zc_mock = MagicMock()
    info_mock = MagicMock()
    info_mock.properties = {
        b"device_id": local_id.encode("utf-8"),
        b"device_name": b"MyPC",
        b"port": b"52525",
    }
    info_mock.addresses = [socket.inet_aton("192.168.1.50")]
    info_mock.port = 52525
    zc_mock.get_service_info.return_value = info_mock

    service.handle_service_added(zc_mock, "_opendrop._tcp.local.", f"MyPC_{local_id[:8]}._opendrop._tcp.local.")

    # Self must NOT be in discovered devices list
    assert len(service.get_devices()) == 0


def test_discovery_adds_peer_and_prevents_duplicate() -> None:
    local_id = "my-unique-uuid-1234"
    peer_id = "remote-peer-uuid-5678"

    discovered_list = []

    def on_peer_found(d: Device) -> None:
        discovered_list.append(d)

    service = DiscoveryService(
        device_id=local_id,
        device_name="MyPC",
        port=52525,
        on_device_discovered=on_peer_found,
    )

    zc_mock = MagicMock()
    info_mock = MagicMock()
    info_mock.properties = {
        b"device_id": peer_id.encode("utf-8"),
        b"device_name": b"Laptop-User",
        b"port": b"52525",
    }
    info_mock.addresses = [socket.inet_aton("192.168.1.100")]
    info_mock.port = 52525
    zc_mock.get_service_info.return_value = info_mock

    svc_name = f"Laptop-User_{peer_id[:8]}._opendrop._tcp.local."

    # First announcement
    service.handle_service_added(zc_mock, "_opendrop._tcp.local.", svc_name)
    assert len(service.get_devices()) == 1
    assert service.get_devices()[0].device_id == peer_id
    assert service.get_devices()[0].device_name == "Laptop-User"
    assert len(discovered_list) == 1

    # Second announcement with same ID (e.g. IP refresh or update) - NO duplicate!
    service.handle_service_added(zc_mock, "_opendrop._tcp.local.", svc_name)
    assert len(service.get_devices()) == 1
    # on_peer_found callback is only called once for brand new devices
    assert len(discovered_list) == 1

    # Departure of peer
    removed_ids = []
    service.on_device_removed = lambda tid: removed_ids.append(tid)

    service.handle_service_removed("_opendrop._tcp.local.", svc_name)
    assert len(service.get_devices()) == 0
    assert removed_ids == [peer_id]
