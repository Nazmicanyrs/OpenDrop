"""mDNS / DNS-SD device discovery service using Zeroconf.
"""

import logging
import socket
import threading
import time
from typing import Callable, Dict, List, Optional

from zeroconf import IPVersion, ServiceBrowser, ServiceInfo, ServiceListener, Zeroconf

from opendrop.constants import DEFAULT_PORT, SERVICE_TYPE
from opendrop.models import Device

logger = logging.getLogger(__name__)


def get_local_ip() -> str:
    """Determine the primary local IPv4 address connected to the LAN."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Connecting to an external IP doesn't actually send traffic, but selects the active routing interface
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


class OpenDropServiceListener(ServiceListener):
    """Listens for OpenDrop Zeroconf service announcements and departures."""

    def __init__(self, discovery_service: "DiscoveryService") -> None:
        self.discovery_service = discovery_service

    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Called when a service is discovered."""
        self.discovery_service.handle_service_added(zc, type_, name)

    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Called when a service disappears."""
        self.discovery_service.handle_service_removed(type_, name)

    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Called when service properties are updated."""
        self.discovery_service.handle_service_added(zc, type_, name)


class DiscoveryService:
    """Manages publishing local device service and discovering peer devices on the LAN."""

    def __init__(
        self,
        device_id: str,
        device_name: str,
        port: int = DEFAULT_PORT,
        on_device_discovered: Optional[Callable[[Device], None]] = None,
        on_device_removed: Optional[Callable[[str], None]] = None,
        on_devices_updated: Optional[Callable[[List[Device]], None]] = None,
    ) -> None:
        self.device_id = device_id
        self.device_name = device_name
        self.port = port

        self.on_device_discovered = on_device_discovered
        self.on_device_removed = on_device_removed
        self.on_devices_updated = on_devices_updated

        self._zeroconf: Optional[Zeroconf] = None
        self._browser: Optional[ServiceBrowser] = None
        self._service_info: Optional[ServiceInfo] = None

        # Cache of discovered devices: device_id -> Device
        self._devices: Dict[str, Device] = {}
        # Mapping service_name -> device_id for removal lookup
        self._name_to_device_id: Dict[str, str] = {}
        self._lock = threading.Lock()
        self._running = False

    def start(self) -> None:
        """Start advertising this node and browsing for peers."""
        if self._running:
            return

        self._running = True
        self._zeroconf = Zeroconf(ip_version=IPVersion.V4Only)

        # 1. Register our own service
        local_ip = get_local_ip()
        service_name = f"{self.device_name}_{self.device_id[:8]}.{SERVICE_TYPE}"

        properties = {
            b"device_id": self.device_id.encode("utf-8"),
            b"device_name": self.device_name.encode("utf-8"),
            b"port": str(self.port).encode("utf-8"),
        }

        self._service_info = ServiceInfo(
            type_=SERVICE_TYPE,
            name=service_name,
            addresses=[socket.inet_aton(local_ip)],
            port=self.port,
            properties=properties,
            server=f"{socket.gethostname()}.local.",
        )

        try:
            self._zeroconf.register_service(self._service_info)
            logger.info("Published OpenDrop service: %s on %s:%s", service_name, local_ip, self.port)
        except Exception as exc:
            logger.error("Failed to register Zeroconf service: %s", exc)

        # 2. Browse for other OpenDrop services
        listener = OpenDropServiceListener(self)
        self._browser = ServiceBrowser(self._zeroconf, SERVICE_TYPE, listener)
        logger.info("Started browsing for peer devices on %s", SERVICE_TYPE)

    def handle_service_added(self, zc: Zeroconf, type_: str, name: str) -> None:
        """Process an incoming service announcement."""
        info = zc.get_service_info(type_, name)
        if not info:
            return

        properties = info.properties
        raw_device_id = properties.get(b"device_id")
        raw_device_name = properties.get(b"device_name")
        raw_port = properties.get(b"port")

        if not raw_device_id or not raw_device_name:
            return

        peer_id = raw_device_id.decode("utf-8", errors="ignore")
        peer_name = raw_device_name.decode("utf-8", errors="ignore")

        # Ignore self-announcement!
        if peer_id == self.device_id:
            logger.debug("Filtered out self-advertisement (%s)", peer_id)
            return

        peer_port = int(raw_port.decode("utf-8")) if raw_port else info.port
        if not info.addresses:
            return

        peer_ip = socket.inet_ntoa(info.addresses[0])

        device = Device(
            device_id=peer_id,
            device_name=peer_name,
            ip_address=peer_ip,
            port=peer_port,
            last_seen=time.time(),
        )

        with self._lock:
            is_new = peer_id not in self._devices
            self._devices[peer_id] = device
            self._name_to_device_id[name] = peer_id
            devices_list = list(self._devices.values())

        logger.info("Discovered OpenDrop peer: %s (%s:%s)", peer_name, peer_ip, peer_port)

        if is_new and self.on_device_discovered:
            self.on_device_discovered(device)

        if self.on_devices_updated:
            self.on_devices_updated(devices_list)

    def handle_service_removed(self, type_: str, name: str) -> None:
        """Process departure of a peer service."""
        with self._lock:
            peer_id = self._name_to_device_id.pop(name, None)
            if not peer_id:
                return
            removed_device = self._devices.pop(peer_id, None)
            devices_list = list(self._devices.values())

        if removed_device:
            logger.info("Peer device departed: %s (%s)", removed_device.device_name, peer_id)
            if self.on_device_removed:
                self.on_device_removed(peer_id)
            if self.on_devices_updated:
                self.on_devices_updated(devices_list)

    def get_devices(self) -> List[Device]:
        """Return a list of all currently known active peers."""
        with self._lock:
            return list(self._devices.values())

    def stop(self) -> None:
        """Unregister local service and clean up Zeroconf browser."""
        if not self._running:
            return

        self._running = False
        logger.info("Stopping OpenDrop discovery service...")

        if self._browser:
            self._browser.cancel()
            self._browser = None

        if self._zeroconf:
            if self._service_info:
                try:
                    self._zeroconf.unregister_service(self._service_info)
                except Exception as exc:
                    logger.warning("Error unregistering service: %s", exc)
                self._service_info = None

            self._zeroconf.close()
            self._zeroconf = None

        with self._lock:
            self._devices.clear()
            self._name_to_device_id.clear()

        logger.info("OpenDrop discovery stopped.")
