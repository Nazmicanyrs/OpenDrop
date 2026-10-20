"""Tests for OpenDrop phone-to-phone web relay transfers and discovery.
"""

import pytest
from starlette.testclient import TestClient

from opendrop.network.server import APIServer
from opendrop.storage.history import HistoryManager
from opendrop.storage.settings import SettingsManager


@pytest.fixture
def test_server(tmp_path):
    settings_file = tmp_path / "settings.json"
    history_file = tmp_path / "history.json"
    download_dir = tmp_path / "downloads"
    download_dir.mkdir(parents=True, exist_ok=True)

    settings_mgr = SettingsManager(config_path=settings_file)
    settings_mgr.update_download_dir(download_dir)
    history_mgr = HistoryManager(history_path=history_file)

    server = APIServer(settings_mgr=settings_mgr, history_mgr=history_mgr)
    return server


def test_web_portal_serves_html(test_server):
    client = TestClient(test_server.app)
    response = client.get("/")
    assert response.status_code == 200
    assert "OpenDrop" in response.text
    assert "Hedef Cihaz Seçin" in response.text


def test_web_peer_registration_and_discovery(test_server):
    client = TestClient(test_server.app)

    # Phone A registers
    resp_a = client.post("/api/v1/web/peer", json={
        "peer_id": "phone-a",
        "peer_name": "Ahmet iPhone"
    })
    assert resp_a.status_code == 200
    data_a = resp_a.json()
    assert data_a["status"] == "registered"
    assert "host_info" in data_a

    # Phone B registers
    resp_b = client.post("/api/v1/web/peer", json={
        "peer_id": "phone-b",
        "peer_name": "Mehmet Android"
    })
    assert resp_b.status_code == 200
    data_b = resp_b.json()

    # Phone B should see Phone A in peers list
    peers_for_b = data_b.get("peers", [])
    assert any(p["peer_id"] == "phone-a" for p in peers_for_b)


def test_web_relay_transfer_workflow(test_server):
    client = TestClient(test_server.app)

    # 1. Register both phones
    client.post("/api/v1/web/peer", json={"peer_id": "phone-a", "peer_name": "Ahmet iPhone"})
    client.post("/api/v1/web/peer", json={"peer_id": "phone-b", "peer_name": "Mehmet Android"})

    # 2. Phone A requests to send file to Phone B
    req_res = client.post("/api/v1/web/transfer/request", json={
        "sender_id": "phone-a",
        "sender_name": "Ahmet iPhone",
        "target_id": "phone-b",
        "filename": "tatil_fotografi.jpg",
        "size": 1024,
        "sha256": "abc"
    })
    assert req_res.status_code == 200
    transfer_id = req_res.json()["transfer_id"]

    # 3. Phone B does heartbeat and receives the pending request
    hb_b = client.post("/api/v1/web/peer", json={"peer_id": "phone-b", "peer_name": "Mehmet Android"})
    assert hb_b.status_code == 200
    pending_list = hb_b.json().get("pending_requests", [])
    assert len(pending_list) == 1
    assert pending_list[0]["transfer_id"] == transfer_id
    assert pending_list[0]["filename"] == "tatil_fotografi.jpg"

    # 4. Phone B accepts the transfer
    dec_res = client.post("/api/v1/web/transfer/decision", json={
        "transfer_id": transfer_id,
        "peer_id": "phone-b",
        "accepted": True
    })
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "accepted"
    token = dec_res.json()["token"]
    assert token is not None

    # 5. Phone A checks status and gets the token
    status_res = client.get(f"/api/v1/web/transfer/{transfer_id}/status")
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "ACCEPTED"
    assert status_res.json()["token"] == token

    # 6. Phone A uploads file stream with token
    file_bytes = b"Hello from Phone A to Phone B through OpenDrop Relay!"
    upload_res = client.post(
        f"/api/v1/web/transfer/upload/{transfer_id}",
        params={"token": token},
        content=file_bytes
    )
    assert upload_res.status_code == 200
    assert upload_res.json()["status"] == "ready"

    # 7. Phone B checks status or heartbeat and sees ready downloads
    hb_b2 = client.post("/api/v1/web/peer", json={"peer_id": "phone-b", "peer_name": "Mehmet Android"})
    ready_list = hb_b2.json().get("ready_downloads", [])
    assert len(ready_list) == 1
    assert ready_list[0]["transfer_id"] == transfer_id

    # 8. Phone B downloads the file
    down_res = client.get(f"/api/v1/web/transfer/download/{transfer_id}")
    assert down_res.status_code == 200
    assert down_res.content == file_bytes


def test_web_relay_transfer_rejection(test_server):
    client = TestClient(test_server.app)

    # Phone A requests to send file to Phone B
    req_res = client.post("/api/v1/web/transfer/request", json={
        "sender_id": "phone-a",
        "sender_name": "Ahmet iPhone",
        "target_id": "phone-b",
        "filename": "gizli.pdf",
        "size": 512,
    })
    transfer_id = req_res.json()["transfer_id"]

    # Phone B rejects the transfer
    dec_res = client.post("/api/v1/web/transfer/decision", json={
        "transfer_id": transfer_id,
        "peer_id": "phone-b",
        "accepted": False
    })
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "rejected"

    # Phone A checks status and sees REJECTED
    status_res = client.get(f"/api/v1/web/transfer/{transfer_id}/status")
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "REJECTED"
