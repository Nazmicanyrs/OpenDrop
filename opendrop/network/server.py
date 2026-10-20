"""FastAPI server for handling OpenDrop incoming transfer requests, streaming uploads, and status queries.
"""

import asyncio
import hashlib
import logging
import os
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse

from opendrop.constants import (
    APP_VERSION,
    CHUNK_SIZE,
    PART_EXTENSION,
    TransferDirection,
    TransferStatus,
)
from opendrop.models import (
    Device,
    DeviceInfoResponse,
    HistoryItem,
    Transfer,
    TransferDecisionResponse,
    TransferRequestPayload,
    TransferStatusResponse,
)
from opendrop.network.discovery import get_local_ip
from opendrop.network.web_portal import WEB_PORTAL_HTML
from opendrop.security.hashing import (
    SecurityError,
    cleanup_part_file,
    get_safe_destination_path,
    resolve_filename_collision,
    sanitize_filename,
)
from opendrop.config import get_relay_temp_dir
from opendrop.security.tokens import TokenManager
from opendrop.storage.history import HistoryManager
from opendrop.storage.settings import SettingsManager

logger = logging.getLogger(__name__)


class APIServer:
    """Encapsulates the FastAPI REST server and manages transfer session lifecycles."""

    def __init__(
        self,
        settings_mgr: SettingsManager,
        history_mgr: HistoryManager,
        on_transfer_requested: Optional[Callable[[Transfer], None]] = None,
        on_transfer_progress: Optional[Callable[[str, int, int], None]] = None,
        on_transfer_completed: Optional[Callable[[Transfer], None]] = None,
        on_transfer_failed: Optional[Callable[[str, str], None]] = None,
        on_web_peer_active: Optional[Callable[[Device], None]] = None,
        on_web_peer_removed: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.settings_mgr = settings_mgr
        self.history_mgr = history_mgr
        self.token_manager = TokenManager()

        self.on_transfer_requested = on_transfer_requested
        self.on_transfer_progress = on_transfer_progress
        self.on_transfer_completed = on_transfer_completed
        self.on_transfer_failed = on_transfer_failed
        self.on_web_peer_active = on_web_peer_active
        self.on_web_peer_removed = on_web_peer_removed

        # Active transfers: transfer_id -> Transfer
        self._transfers: Dict[str, Transfer] = {}
        # Decision events for pending transfer requests: transfer_id -> asyncio.Event
        self._decision_events: Dict[str, asyncio.Event] = {}
        # Decision values: transfer_id -> bool (accepted or rejected)
        self._decision_values: Dict[str, bool] = {}

        # Web portal peers and shared files
        self._web_peers: Dict[str, Device] = {}
        self._web_peer_last_seen: Dict[str, float] = {}  # peer_id -> timestamp
        self._shared_web_files: Dict[str, List[dict]] = {}  # peer_id -> list of file metadata
        self._file_store: Dict[str, Path] = {}  # file_id -> local Path
        self._web_relay_transfers: Dict[str, dict] = {}  # transfer_id -> relay metadata

        self._lock = threading.Lock()
        self._server: Optional[uvicorn.Server] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_watchdog = threading.Event()
        self._watchdog_thread: Optional[threading.Thread] = None
        self.app = self._create_app()

    def _create_app(self) -> FastAPI:
        """Create and configure FastAPI routes."""
        app = FastAPI(title="OpenDrop Node API", version=APP_VERSION)

        @app.get("/", response_class=HTMLResponse)
        async def web_portal_root() -> HTMLResponse:
            """Serve the OpenDrop Web Portal for mobile devices and web browsers."""
            return HTMLResponse(content=WEB_PORTAL_HTML)

        @app.post("/api/v1/web/peer")
        async def register_web_peer(request: Request) -> JSONResponse:
            """Heartbeat from web browser client to register mobile peer and query active network peers."""
            try:
                data = await request.json()
                peer_id = data.get("peer_id", "web-unknown")
                peer_name = data.get("peer_name", "Mobil Tarayıcı")
            except Exception:
                peer_id = "web-unknown"
                peer_name = "Mobil Tarayıcı"

            # Detect client IP
            client_ip = request.client.host if request.client else "127.0.0.1"
            if client_ip == "::1" or client_ip.startswith("::ffff:"):
                client_ip = client_ip.replace("::ffff:", "")

            local_ip = get_local_ip()
            is_local = client_ip == local_ip or client_ip in ("127.0.0.1", "::1", "localhost")

            device = Device(
                device_id=peer_id,
                device_name=f"📱 {peer_name}",
                ip_address=client_ip,
                port=self.settings_mgr.settings.port,
            )

            now = time.time()
            with self._lock:
                self._web_peers[peer_id] = device
                self._web_peer_last_seen[peer_id] = now
                shared = self._shared_web_files.get(peer_id, [])

                # Collect other active peers on the web portal
                other_peers = []
                for pid, dev in self._web_peers.items():
                    if pid != peer_id:
                        other_peers.append({
                            "peer_id": dev.device_id,
                            "peer_name": dev.device_name,
                            "ip_address": dev.ip_address,
                        })

                # Check for pending transfer requests targeting this peer
                pending_requests = []
                for tid, t in self._web_relay_transfers.items():
                    if t.get("target_id") == peer_id and t.get("status") == "PENDING":
                        pending_requests.append({
                            "transfer_id": t["transfer_id"],
                            "sender_id": t["sender_id"],
                            "sender_name": t["sender_name"],
                            "filename": t["filename"],
                            "size": t["size"],
                        })

                # Check for ready-to-download transfers targeting this peer
                ready_downloads = []
                for tid, t in self._web_relay_transfers.items():
                    if t.get("target_id") == peer_id and t.get("status") == "READY":
                        ready_downloads.append({
                            "transfer_id": t["transfer_id"],
                            "sender_name": t["sender_name"],
                            "filename": t["filename"],
                            "size": t["size"],
                        })

            if not is_local and self.on_web_peer_active:
                self.on_web_peer_active(device)

            host_info = {
                "device_id": self.settings_mgr.settings.device_id,
                "device_name": f"💻 {self.settings_mgr.settings.device_name} (Ana Bilgisayar)",
                "port": self.settings_mgr.settings.port,
                "ip_address": local_ip,
            }

            return JSONResponse(content={
                "status": "registered",
                "is_local": is_local,
                "shared_files": shared,
                "peers": other_peers,
                "pending_requests": pending_requests,
                "ready_downloads": ready_downloads,
                "host_info": host_info,
            })

        @app.post("/api/v1/web/peer/disconnect")
        async def disconnect_web_peer(request: Request) -> JSONResponse:
            """Immediate departure notification when browser tab or app is closed."""
            try:
                data = await request.json()
                peer_id = data.get("peer_id")
            except Exception:
                peer_id = None

            if peer_id:
                with self._lock:
                    self._web_peers.pop(peer_id, None)
                    self._web_peer_last_seen.pop(peer_id, None)
                if self.on_web_peer_removed:
                    self.on_web_peer_removed(peer_id)
                logger.info("Web peer disconnected via beforeunload: %s", peer_id)

            return JSONResponse(content={"status": "disconnected"})

        @app.post("/api/v1/web/transfer/request")
        async def web_transfer_request(request: Request) -> JSONResponse:
            """A web peer requests to send a file to another web peer."""
            try:
                data = await request.json()
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid JSON body")

            sender_id = data.get("sender_id")
            sender_name = data.get("sender_name", "Mobil Cihaz")
            target_id = data.get("target_id")
            raw_filename = data.get("filename", "isimsiz_dosya")
            filename = sanitize_filename(raw_filename)
            size = int(data.get("size", 0))
            sha256_hash = data.get("sha256", "")

            if not sender_id or not target_id:
                raise HTTPException(status_code=400, detail="Missing sender_id or target_id")

            transfer_id = str(uuid.uuid4())
            with self._lock:
                self._web_relay_transfers[transfer_id] = {
                    "transfer_id": transfer_id,
                    "sender_id": sender_id,
                    "sender_name": sender_name,
                    "target_id": target_id,
                    "filename": filename,
                    "size": size,
                    "sha256": sha256_hash,
                    "status": "PENDING",
                    "created_at": time.time(),
                    "token": None,
                    "temp_file_path": None,
                    "error_message": None,
                }

            logger.info("Web relay request created: %s (%s -> %s for '%s')", transfer_id, sender_name, target_id, filename)
            return JSONResponse(content={
                "status": "pending",
                "transfer_id": transfer_id,
            })

        @app.post("/api/v1/web/transfer/decision")
        async def web_transfer_decision(request: Request) -> JSONResponse:
            """Target web peer accepts or rejects an incoming transfer request."""
            try:
                data = await request.json()
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid JSON body")

            transfer_id = data.get("transfer_id")
            peer_id = data.get("peer_id")
            accepted = bool(data.get("accepted", False))

            with self._lock:
                t = self._web_relay_transfers.get(transfer_id)
                if not t:
                    raise HTTPException(status_code=404, detail="Transfer not found")
                if t.get("target_id") != peer_id:
                    raise HTTPException(status_code=403, detail="Unauthorized target peer")

                if accepted:
                    token = self.token_manager.generate_token(transfer_id)
                    t["status"] = "ACCEPTED"
                    t["token"] = token
                    logger.info("Web relay transfer %s accepted by target %s", transfer_id, peer_id)
                    return JSONResponse(content={"status": "accepted", "transfer_id": transfer_id, "token": token})
                else:
                    t["status"] = "REJECTED"
                    logger.info("Web relay transfer %s rejected by target %s", transfer_id, peer_id)
                    return JSONResponse(content={"status": "rejected", "transfer_id": transfer_id})

        @app.get("/api/v1/web/transfer/{transfer_id}/status")
        async def web_transfer_status(transfer_id: str) -> JSONResponse:
            """Query the state of a web relay transfer."""
            with self._lock:
                t = self._web_relay_transfers.get(transfer_id)
                if not t:
                    raise HTTPException(status_code=404, detail="Transfer not found")

                return JSONResponse(content={
                    "transfer_id": t["transfer_id"],
                    "status": t["status"],
                    "token": t.get("token"),
                    "filename": t["filename"],
                    "size": t["size"],
                    "sender_name": t["sender_name"],
                    "error": t.get("error_message"),
                })

        @app.post("/api/v1/web/transfer/upload/{transfer_id}")
        async def web_transfer_upload(
            transfer_id: str,
            request: Request,
            token: Optional[str] = Query(None),
            x_transfer_token: Optional[str] = Header(None, alias="X-Transfer-Token"),
        ) -> JSONResponse:
            """Stream uploaded file for web relay transfer into a temporary relay cache."""
            actual_token = token or x_transfer_token
            if not actual_token:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing transfer token")

            if not self.token_manager.validate_and_consume(actual_token, transfer_id):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid, expired, or used token")

            with self._lock:
                t = self._web_relay_transfers.get(transfer_id)
                if not t:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found")
                t["status"] = "TRANSFERRING"

            relay_dir = get_relay_temp_dir()
            safe_name = f"{transfer_id}_{t['filename']}"
            temp_path = relay_dir / safe_name

            try:
                with open(temp_path, "wb") as f:
                    async for chunk in request.stream():
                        if chunk:
                            f.write(chunk)

                with self._lock:
                    t["status"] = "READY"
                    t["temp_file_path"] = temp_path

                logger.info("Web relay upload finished: %s saved to %s", transfer_id, temp_path)
                return JSONResponse(content={"status": "ready", "transfer_id": transfer_id})
            except Exception as stream_err:
                logger.error("Web relay upload stream failed for %s: %s", transfer_id, stream_err)
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except Exception:
                        pass
                with self._lock:
                    t["status"] = "FAILED"
                    t["error_message"] = str(stream_err)
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Upload stream failed")

        @app.get("/api/v1/web/transfer/download/{transfer_id}")
        async def web_transfer_download(transfer_id: str):
            """Allow recipient to download relayed file."""
            with self._lock:
                t = self._web_relay_transfers.get(transfer_id)
                if not t:
                    raise HTTPException(status_code=404, detail="Transfer not found")
                temp_path = t.get("temp_file_path")
                curr_status = t.get("status")
                filename = t.get("filename", "download")

            if curr_status != "READY" or not temp_path or not Path(temp_path).exists():
                raise HTTPException(status_code=404, detail="Relayed file is not ready or has expired")

            with self._lock:
                t["status"] = "COMPLETED"

            return FileResponse(
                path=str(temp_path),
                filename=filename,
                media_type="application/octet-stream",
            )

        @app.get("/api/v1/web/download/{file_id}")
        async def download_web_file(file_id: str):
            """Allow web browser to download file shared from desktop."""
            with self._lock:
                file_path = self._file_store.get(file_id)

            if not file_path or not file_path.exists():
                raise HTTPException(status_code=404, detail="File not found or expired")

            return FileResponse(
                path=str(file_path),
                filename=file_path.name,
                media_type="application/octet-stream",
            )

        @app.get("/api/v1/device", response_model=DeviceInfoResponse)
        async def get_device_info() -> DeviceInfoResponse:
            """Provide this node's identification to remote peers."""
            s = self.settings_mgr.settings
            return DeviceInfoResponse(
                device_id=s.device_id,
                device_name=s.device_name,
                port=s.port,
                version=APP_VERSION,
            )

        @app.post("/api/v1/transfer/request", response_model=TransferDecisionResponse)
        async def request_transfer(payload: TransferRequestPayload) -> TransferDecisionResponse:
            """Sender asks permission to send a file. The receiver prompts the user."""
            transfer_id = str(uuid.uuid4())
            sanitized_name = sanitize_filename(payload.filename)

            transfer = Transfer(
                transfer_id=transfer_id,
                sender_device_id=payload.device_id,
                sender_device_name=payload.device_name,
                filename=sanitized_name,
                size=payload.size,
                expected_sha256=payload.sha256.lower().strip(),
                status=TransferStatus.PENDING,
            )

            decision_event = asyncio.Event()

            with self._lock:
                self._transfers[transfer_id] = transfer
                self._decision_events[transfer_id] = decision_event

            logger.info(
                "Incoming transfer request: '%s' (%s bytes) from %s (%s)",
                sanitized_name,
                payload.size,
                payload.device_name,
                transfer_id,
            )

            # Notify UI to display acceptance dialog
            if self.on_transfer_requested:
                self.on_transfer_requested(transfer)

            # Await user approval or timeout (60 seconds)
            try:
                await asyncio.wait_for(decision_event.wait(), timeout=60.0)
            except asyncio.TimeoutError:
                logger.warning("Transfer request timed out for %s", transfer_id)
                self._set_decision(transfer_id, False, "Transfer request timed out waiting for user response")

            with self._lock:
                accepted = self._decision_values.get(transfer_id, False)
                self._decision_events.pop(transfer_id, None)
                self._decision_values.pop(transfer_id, None)

            if accepted:
                token = self.token_manager.generate_token(transfer_id)
                with self._lock:
                    transfer.status = TransferStatus.ACCEPTED
                    transfer.token = token

                return TransferDecisionResponse(
                    accepted=True,
                    transfer_id=transfer_id,
                    token=token,
                    message="Transfer accepted by user",
                )
            else:
                with self._lock:
                    transfer.status = TransferStatus.REJECTED

                # Record rejection in history
                self.history_mgr.add_item(
                    HistoryItem(
                        transfer_id=transfer_id,
                        direction=TransferDirection.INCOMING,
                        device_name=payload.device_name,
                        filename=sanitized_name,
                        size=payload.size,
                        status=TransferStatus.REJECTED,
                    )
                )

                return TransferDecisionResponse(
                    accepted=False,
                    transfer_id=transfer_id,
                    token=None,
                    message="Transfer rejected by user or timed out",
                )

        @app.post("/api/v1/transfer/{transfer_id}")
        async def upload_transfer_file(
            transfer_id: str,
            request: Request,
            x_transfer_token: Optional[str] = Header(None, alias="X-Transfer-Token"),
            token_query: Optional[str] = Query(None, alias="token"),
        ) -> JSONResponse:
            """Stream uploaded file directly to a temporary .part file and verify SHA-256."""
            token = x_transfer_token or token_query
            if not token:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing transfer token")

            # Validate and consume token (enforcing single-use)
            if not self.token_manager.validate_and_consume(token, transfer_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid, expired, or already consumed transfer token",
                )

            with self._lock:
                transfer = self._transfers.get(transfer_id)
                if not transfer:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found")
                transfer.status = TransferStatus.TRANSFERRING

            download_dir = Path(self.settings_mgr.settings.download_dir).resolve()
            download_dir.mkdir(parents=True, exist_ok=True)

            try:
                # Prepare safe part file path
                part_filename = f"{transfer.filename}{PART_EXTENSION}"
                part_path = get_safe_destination_path(download_dir, part_filename)
            except SecurityError as sec_err:
                with self._lock:
                    transfer.status = TransferStatus.FAILED
                    transfer.error_message = str(sec_err)
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(sec_err))

            # Stream body to disk and calculate SHA-256 on the fly
            hasher = hashlib.sha256()
            received_bytes = 0

            try:
                with open(part_path, "wb") as f:
                    async for chunk in request.stream():
                        if not chunk:
                            continue
                        f.write(chunk)
                        hasher.update(chunk)
                        received_bytes += len(chunk)

                        with self._lock:
                            transfer.received_bytes = received_bytes

                        if self.on_transfer_progress:
                            self.on_transfer_progress(transfer_id, received_bytes, transfer.size)

            except Exception as stream_err:
                logger.error("Error during streaming upload for %s: %s", transfer_id, stream_err)
                cleanup_part_file(part_path)
                with self._lock:
                    transfer.status = TransferStatus.FAILED
                    transfer.error_message = f"Upload stream interrupted: {stream_err}"
                if self.on_transfer_failed:
                    self.on_transfer_failed(transfer_id, transfer.error_message)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Upload stream interrupted",
                )

            # Check SHA-256 checksum
            actual_sha256 = hasher.hexdigest().lower()
            expected_hash = (transfer.expected_sha256 or "").lower().strip()
            # On mobile web browsers on plain HTTP, SubtleCrypto cannot run, so sender provides empty or 'auto'
            is_placeholder_hash = expected_hash in ("", "auto", "none", "skip") or expected_hash == ("0" * 64)

            if not is_placeholder_hash and actual_sha256 != expected_hash:
                logger.error(
                    "Checksum mismatch for %s: expected %s, got %s",
                    transfer_id,
                    expected_hash,
                    actual_sha256,
                )
                cleanup_part_file(part_path)
                with self._lock:
                    transfer.status = TransferStatus.FAILED
                    transfer.error_message = "SHA-256 checksum mismatch. Corrupted file discarded."

                self.history_mgr.add_item(
                    HistoryItem(
                        transfer_id=transfer_id,
                        direction=TransferDirection.INCOMING,
                        device_name=transfer.sender_device_name,
                        filename=transfer.filename,
                        size=transfer.size,
                        status=TransferStatus.FAILED,
                    )
                )

                if self.on_transfer_failed:
                    self.on_transfer_failed(transfer_id, transfer.error_message)

                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="SHA-256 checksum verification failed",
                )

            # Record verified or auto-computed hash
            transfer.expected_sha256 = actual_sha256

            # Verification succeeded! Rename from .part to collision-free final filename
            final_path = resolve_filename_collision(download_dir, transfer.filename)
            try:
                shutil.move(str(part_path), str(final_path))
            except Exception as move_err:
                logger.error("Failed to rename completed part file: %s", move_err)
                cleanup_part_file(part_path)
                with self._lock:
                    transfer.status = TransferStatus.FAILED
                    transfer.error_message = f"Failed to save final file: {move_err}"
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to finalize received file",
                )

            logger.info("File successfully received and saved as %s", final_path)
            with self._lock:
                transfer.status = TransferStatus.COMPLETED
                transfer.received_bytes = transfer.size

            # Persist to history
            self.history_mgr.add_item(
                HistoryItem(
                    transfer_id=transfer_id,
                    direction=TransferDirection.INCOMING,
                    device_name=transfer.sender_device_name,
                    filename=final_path.name,
                    size=transfer.size,
                    status=TransferStatus.COMPLETED,
                )
            )

            if self.on_transfer_completed:
                self.on_transfer_completed(transfer)

            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={
                    "status": "completed",
                    "transfer_id": transfer_id,
                    "saved_as": final_path.name,
                    "sha256": actual_sha256,
                },
            )

        @app.get("/api/v1/transfer/{transfer_id}/status", response_model=TransferStatusResponse)
        async def get_transfer_status(transfer_id: str) -> TransferStatusResponse:
            """Query the current state of a transfer session."""
            with self._lock:
                transfer = self._transfers.get(transfer_id)
                if not transfer:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found")

                return TransferStatusResponse(
                    transfer_id=transfer.transfer_id,
                    status=transfer.status,
                    received_bytes=transfer.received_bytes,
                    size=transfer.size,
                    error=transfer.error_message,
                )

        return app

    def _set_decision(self, transfer_id: str, accepted: bool, reason: str = "") -> None:
        """Internal helper to set decision and signal waiting coroutine."""
        with self._lock:
            self._decision_values[transfer_id] = accepted
            ev = self._decision_events.get(transfer_id)
            if ev:
                # Trigger event in server's running asyncio loop
                loop = ev._loop
                if loop and loop.is_running():
                    loop.call_soon_threadsafe(ev.set)
                else:
                    ev.set()

    def accept_transfer(self, transfer_id: str) -> None:
        """Called by GUI / receiver when user clicks 'Accept'."""
        self._set_decision(transfer_id, True)

    def reject_transfer(self, transfer_id: str) -> None:
        """Called by GUI / receiver when user clicks 'Reject'."""
        self._set_decision(transfer_id, False, "User rejected file transfer")

    def get_transfer(self, transfer_id: str) -> Optional[Transfer]:
        """Fetch transfer model by ID."""
        with self._lock:
            return self._transfers.get(transfer_id)

    def share_file_with_peer(self, peer_id: str, file_path: Path) -> str:
        """Expose a file for web client download."""
        file_id = str(uuid.uuid4())
        with self._lock:
            self._file_store[file_id] = file_path
            if peer_id not in self._shared_web_files:
                self._shared_web_files[peer_id] = []
            self._shared_web_files[peer_id].insert(0, {
                "file_id": file_id,
                "filename": file_path.name,
                "size": file_path.stat().st_size,
            })
        return file_id

    def _watch_web_peers(self) -> None:
        """Periodically check web peer heartbeats, prune disconnected clients, and clean up old relay transfers."""
        while not self._stop_watchdog.is_set():
            time.sleep(2.0)
            now = time.time()
            expired_ids = []
            with self._lock:
                for peer_id, last_seen in list(self._web_peer_last_seen.items()):
                    if now - last_seen > 6.0:  # 6 seconds without heartbeat
                        expired_ids.append(peer_id)
                        self._web_peers.pop(peer_id, None)
                        self._web_peer_last_seen.pop(peer_id, None)

                # Clean up old relay transfers (older than 10 minutes)
                for tid, t in list(self._web_relay_transfers.items()):
                    if now - t.get("created_at", now) > 600.0:
                        temp_p = t.get("temp_file_path")
                        if temp_p and isinstance(temp_p, Path) and temp_p.exists():
                            try:
                                temp_p.unlink()
                            except Exception:
                                pass
                        self._web_relay_transfers.pop(tid, None)

            for exp_id in expired_ids:
                logger.info("Web peer timed out and removed: %s", exp_id)
                if self.on_web_peer_removed:
                    self.on_web_peer_removed(exp_id)

    def start(self) -> None:
        """Start Uvicorn server in a dedicated background daemon thread."""
        if self._thread and self._thread.is_alive():
            return

        # Start watchdog for mobile/web peers
        self._stop_watchdog.clear()
        self._watchdog_thread = threading.Thread(target=self._watch_web_peers, daemon=True, name="OpenDrop-WebWatchdog")
        self._watchdog_thread.start()

        port = self.settings_mgr.settings.port
        config = uvicorn.Config(
            app=self.app,
            host="0.0.0.0",
            port=port,
            log_level="warning",
            access_log=False,
        )
        self._server = uvicorn.Server(config)

        def run_server() -> None:
            logger.info("Starting OpenDrop API server on port %s", port)
            self._server.run()

        self._thread = threading.Thread(target=run_server, daemon=True, name="OpenDrop-APIServer")
        self._thread.start()

    def stop(self) -> None:
        """Signal Uvicorn server and watchdog to gracefully shut down."""
        self._stop_watchdog.set()
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            self._watchdog_thread.join(timeout=2.0)
            self._watchdog_thread = None

        if self._server:
            self._server.should_exit = True
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
            self._thread = None
        logger.info("OpenDrop API server stopped.")
