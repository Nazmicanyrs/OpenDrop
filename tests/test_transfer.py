"""End-to-end and component tests for transfer request, authorization, streaming, and verification.
"""

import hashlib
from pathlib import Path
import pytest
from starlette.testclient import TestClient

from opendrop.constants import TransferStatus
from opendrop.models import SettingsModel, Transfer
from opendrop.network.server import APIServer
from opendrop.storage.history import HistoryManager
from opendrop.storage.settings import SettingsManager


@pytest.fixture
def test_environment(tmp_path: Path):
    settings_file = tmp_path / "settings.json"
    history_file = tmp_path / "history.json"
    download_dir = tmp_path / "downloads"
    download_dir.mkdir()

    settings_mgr = SettingsManager(config_path=settings_file)
    settings_mgr.update_download_dir(download_dir)
    history_mgr = HistoryManager(history_path=history_file)

    server = APIServer(settings_mgr=settings_mgr, history_mgr=history_mgr)
    client = TestClient(server.app)

    return {
        "server": server,
        "client": client,
        "download_dir": download_dir,
        "history_mgr": history_mgr,
        "settings_mgr": settings_mgr,
    }


def test_device_info_endpoint(test_environment) -> None:
    client = test_environment["client"]
    resp = client.get("/api/v1/device")
    assert resp.status_code == 200
    data = resp.json()
    assert "device_id" in data
    assert "device_name" in data
    assert "port" in data


def test_transfer_rejection(test_environment) -> None:
    server = test_environment["server"]
    client = test_environment["client"]
    history_mgr = test_environment["history_mgr"]

    # When UI gets request, automatically reject
    def on_request(transfer: Transfer) -> None:
        server.reject_transfer(transfer.transfer_id)

    server.on_transfer_requested = on_request

    req_payload = {
        "device_id": "sender-uuid-999",
        "device_name": "Sender-PC",
        "filename": "document.pdf",
        "size": 1024,
        "sha256": "fakehash123",
    }

    resp = client.post("/api/v1/transfer/request", json=req_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is False
    assert data["token"] is None

    # History should contain rejection
    items = history_mgr.get_items()
    assert len(items) == 1
    assert items[0].status == TransferStatus.REJECTED


def test_transfer_acceptance_and_streaming_upload(test_environment) -> None:
    server = test_environment["server"]
    client = test_environment["client"]
    download_dir = test_environment["download_dir"]
    history_mgr = test_environment["history_mgr"]

    # Automatically accept request
    def on_request(transfer: Transfer) -> None:
        server.accept_transfer(transfer.transfer_id)

    server.on_transfer_requested = on_request

    content = b"Sample binary or text content payload for OpenDrop unit testing! " * 100
    expected_sha256 = hashlib.sha256(content).hexdigest()
    filename = "archive.zip"

    # Step 1: Request
    req_payload = {
        "device_id": "sender-uuid-111",
        "device_name": "Sender-Laptop",
        "filename": filename,
        "size": len(content),
        "sha256": expected_sha256,
    }

    resp = client.post("/api/v1/transfer/request", json=req_payload)
    assert resp.status_code == 200
    decision = resp.json()
    assert decision["accepted"] is True
    transfer_id = decision["transfer_id"]
    token = decision["token"]
    assert token is not None

    # Step 2: Upload with valid token
    headers = {"X-Transfer-Token": token}
    upload_resp = client.post(
        f"/api/v1/transfer/{transfer_id}",
        content=content,
        headers=headers,
    )
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    assert upload_data["status"] == "completed"

    # Check file exists in download dir without .part suffix
    saved_file = download_dir / filename
    assert saved_file.exists()
    assert saved_file.read_bytes() == content

    # Check that .part file is gone
    part_file = download_dir / f"{filename}.part"
    assert not part_file.exists()

    # History should record completion
    items = history_mgr.get_items()
    assert len(items) == 1
    assert items[0].status == TransferStatus.COMPLETED


def test_corrupted_hash_cleans_up_part_file(test_environment) -> None:
    server = test_environment["server"]
    client = test_environment["client"]
    download_dir = test_environment["download_dir"]

    # Accept request
    server.on_transfer_requested = lambda t: server.accept_transfer(t.transfer_id)

    content = b"Good bytes"
    expected_hash = hashlib.sha256(content).hexdigest()

    req_payload = {
        "device_id": "sender-uuid-222",
        "device_name": "Sender-Laptop",
        "filename": "corrupted.bin",
        "size": len(content),
        "sha256": expected_hash,
    }

    resp = client.post("/api/v1/transfer/request", json=req_payload)
    decision = resp.json()
    transfer_id = decision["transfer_id"]
    token = decision["token"]

    # Upload corrupt data instead
    corrupt_content = b"Corrupted bytes injected by network error"
    upload_resp = client.post(
        f"/api/v1/transfer/{transfer_id}",
        content=corrupt_content,
        headers={"X-Transfer-Token": token},
    )

    assert upload_resp.status_code == 400
    assert "checksum" in upload_resp.text.lower()

    # Verify no .part file and no final file remains
    assert not (download_dir / "corrupted.bin").exists()
    assert not (download_dir / "corrupted.bin.part").exists()


def test_web_portal_root(test_environment) -> None:
    client = test_environment["client"]
    resp = client.get("/")
    assert resp.status_code == 200
    assert "OpenDrop" in resp.text
    assert "Web Portal" in resp.text


def test_register_web_peer_and_download(test_environment, tmp_path: Path) -> None:
    server = test_environment["server"]
    client = test_environment["client"]

    active_peers = []
    removed_peers = []
    server.on_web_peer_active = lambda d: active_peers.append(d)
    server.on_web_peer_removed = lambda pid: removed_peers.append(pid)

    # 1. Web peer heartbeat (remote client IP)
    # Using TestClient, client.host is testclient; register succeeds
    resp = client.post("/api/v1/web/peer", json={"peer_id": "web-999", "peer_name": "Samsung Galaxy"})
    assert resp.status_code == 200
    assert len(active_peers) == 1
    assert active_peers[0].device_id == "web-999"
    assert "Samsung Galaxy" in active_peers[0].device_name

    # 2. Share file with web peer
    sample_file = tmp_path / "shared_doc.txt"
    sample_file.write_text("Hello from PC to Phone!")
    file_id = server.share_file_with_peer("web-999", sample_file)

    # Web peer gets shared file list in heartbeat
    hb_resp = client.post("/api/v1/web/peer", json={"peer_id": "web-999", "peer_name": "Samsung Galaxy"})
    data = hb_resp.json()
    assert len(data["shared_files"]) == 1
    assert data["shared_files"][0]["filename"] == "shared_doc.txt"

    # Web peer downloads the file
    dl_resp = client.get(f"/api/v1/web/download/{file_id}")
    assert dl_resp.status_code == 200
    assert dl_resp.text == "Hello from PC to Phone!"

    # 3. Web peer disconnect
    dc_resp = client.post("/api/v1/web/peer/disconnect", json={"peer_id": "web-999"})
    assert dc_resp.status_code == 200
    assert "web-999" in removed_peers


def test_mobile_web_upload_with_empty_hash(test_environment) -> None:
    """Verify that mobile browsers sending files without subtle crypto succeed seamlessly."""
    server = test_environment["server"]
    client = test_environment["client"]
    download_dir = test_environment["download_dir"]

    # Receiver accepts transfer
    server.on_transfer_requested = lambda t: server.accept_transfer(t.transfer_id)

    file_content = b"Mobile photo bytes sent from Android phone over HTTP"

    # 1. Transfer request from mobile phone with empty sha256
    req_payload = {
        "device_id": "web-mobile-777",
        "device_name": "Android Telefon",
        "filename": "camera_photo.jpg",
        "size": len(file_content),
        "sha256": "",  # Empty hash as sent by plain HTTP mobile browsers
    }

    req_resp = client.post("/api/v1/transfer/request", json=req_payload)
    assert req_resp.status_code == 200
    decision = req_resp.json()
    assert decision["accepted"] is True
    transfer_id = decision["transfer_id"]
    token = decision["token"]

    # 2. Upload streaming content with token
    upload_resp = client.post(
        f"/api/v1/transfer/{transfer_id}",
        content=file_content,
        headers={"X-Transfer-Token": token},
    )
    assert upload_resp.status_code == 200
    assert upload_resp.json()["status"] == "completed"

    # Check file exists in download folder
    saved_file = download_dir / "camera_photo.jpg"
    assert saved_file.exists()
    assert saved_file.read_bytes() == file_content
