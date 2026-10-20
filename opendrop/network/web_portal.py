"""Web portal HTML/CSS/JS template for mobile and browser-based file sharing.
Supports sending/receiving files with the Host PC as well as phone-to-phone web relay.
"""

WEB_PORTAL_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>OpenDrop — Web Paylaşım Portalı</title>
    <style>
        :root {
            --bg-color: #0f1013;
            --card-bg: #1a1b20;
            --card-hover: #23252c;
            --card-selected: #1e2638;
            --accent: #2563eb;
            --accent-hover: #1d4ed8;
            --accent-glow: rgba(37, 99, 235, 0.35);
            --text-main: #f3f4f6;
            --text-muted: #9ca3af;
            --border: #2d3139;
            --border-active: #3b82f6;
            --success: #10b981;
            --success-glow: rgba(16, 185, 129, 0.25);
            --danger: #ef4444;
            --warning: #f59e0b;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            -webkit-tap-highlight-color: transparent;
        }

        body {
            background-color: var(--bg-color);
            color: var(--text-main);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 16px;
        }

        .container {
            width: 100%;
            max-width: 520px;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 12px 0;
            border-bottom: 1px solid var(--border);
        }

        .logo {
            font-size: 20px;
            font-weight: 800;
            letter-spacing: -0.5px;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .badge {
            background-color: rgba(37, 99, 235, 0.2);
            color: #60a5fa;
            font-size: 11px;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 12px;
            border: 1px solid rgba(96, 165, 250, 0.3);
        }

        .card {
            background-color: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 14px;
            box-shadow: 0 4px 24px rgba(0, 0, 0, 0.35);
        }

        .card-title {
            font-size: 15px;
            font-weight: 700;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .device-info {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .device-avatar {
            font-size: 30px;
            background: #23252d;
            width: 50px;
            height: 50px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 12px;
            border: 1px solid var(--border);
            flex-shrink: 0;
        }

        .device-text h3 {
            font-size: 15px;
            font-weight: 600;
        }

        .device-text p {
            font-size: 12px;
            color: var(--text-muted);
            margin-top: 2px;
        }

        /* Target Device Picker Styles */
        .peer-selector-grid {
            display: grid;
            grid-template-columns: 1fr;
            gap: 10px;
        }

        .peer-card {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 12px 14px;
            border-radius: 10px;
            background: #15161a;
            border: 1.5px solid var(--border);
            cursor: pointer;
            transition: all 0.2s ease;
        }

        .peer-card:hover {
            border-color: #4b5563;
            background: var(--card-hover);
        }

        .peer-card.active {
            border-color: var(--border-active);
            background: var(--card-selected);
            box-shadow: 0 0 14px var(--accent-glow);
        }

        .peer-left {
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .peer-icon {
            font-size: 24px;
        }

        .peer-meta h4 {
            font-size: 13px;
            font-weight: 600;
        }

        .peer-meta span {
            font-size: 11px;
            color: var(--text-muted);
        }

        .radio-circle {
            width: 18px;
            height: 18px;
            border-radius: 50%;
            border: 2px solid var(--border);
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s ease;
        }

        .peer-card.active .radio-circle {
            border-color: var(--accent);
            background: var(--accent);
        }

        .radio-dot {
            width: 6px;
            height: 6px;
            border-radius: 50%;
            background: white;
            display: none;
        }

        .peer-card.active .radio-dot {
            display: block;
        }

        .upload-zone {
            border: 2px dashed var(--border);
            border-radius: 12px;
            padding: 24px 16px;
            text-align: center;
            cursor: pointer;
            transition: all 0.2s ease;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 8px;
            background: rgba(255, 255, 255, 0.015);
        }

        .upload-zone:hover, .upload-zone.dragover {
            border-color: var(--accent);
            background: rgba(37, 99, 235, 0.08);
        }

        .upload-icon {
            font-size: 34px;
        }

        .upload-text {
            font-size: 14px;
            font-weight: 600;
        }

        .upload-sub {
            font-size: 12px;
            color: var(--text-muted);
        }

        input[type="file"] {
            display: none;
        }

        .btn {
            background-color: var(--accent);
            color: white;
            border: none;
            border-radius: 10px;
            padding: 13px 18px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            width: 100%;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            transition: all 0.2s ease;
        }

        .btn:hover {
            background-color: var(--accent-hover);
        }

        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .progress-box {
            display: none;
            flex-direction: column;
            gap: 8px;
            padding: 14px;
            background: #141518;
            border-radius: 10px;
            border: 1px solid var(--border);
        }

        .progress-header {
            display: flex;
            justify-content: space-between;
            font-size: 12px;
            color: var(--text-muted);
        }

        .progress-bar {
            height: 8px;
            background-color: #2b2d35;
            border-radius: 4px;
            overflow: hidden;
        }

        .progress-fill {
            height: 100%;
            width: 0%;
            background-color: var(--accent);
            transition: width 0.15s ease;
        }

        .incoming-item {
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: #141518;
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 12px;
            margin-top: 8px;
        }

        .incoming-left {
            display: flex;
            align-items: center;
            gap: 10px;
            overflow: hidden;
        }

        .incoming-meta h4 {
            font-size: 13px;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 220px;
        }

        .incoming-meta span {
            font-size: 11px;
            color: var(--text-muted);
        }

        .btn-download {
            background: var(--success);
            color: white;
            border: none;
            border-radius: 8px;
            padding: 7px 14px;
            font-size: 12px;
            font-weight: bold;
            cursor: pointer;
            text-decoration: none;
            white-space: nowrap;
            box-shadow: 0 2px 8px var(--success-glow);
        }

        .status-dot {
            width: 8px;
            height: 8px;
            background-color: var(--success);
            border-radius: 50%;
            display: inline-block;
        }

        /* Modal Dialog for Incoming Transfer Confirmation */
        .modal-overlay {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100vw;
            height: 100vh;
            background: rgba(0, 0, 0, 0.75);
            backdrop-filter: blur(4px);
            z-index: 9999;
            align-items: center;
            justify-content: center;
            padding: 16px;
        }

        .modal-box {
            background: #1b1c22;
            border: 1px solid #374151;
            border-radius: 16px;
            width: 100%;
            max-width: 440px;
            padding: 24px;
            display: flex;
            flex-direction: column;
            gap: 16px;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.6);
            animation: modalFadeIn 0.25s cubic-bezier(0.16, 1, 0.3, 1);
        }

        @keyframes modalFadeIn {
            from {
                opacity: 0;
                transform: scale(0.95);
            }
            to {
                opacity: 1;
                transform: scale(1);
            }
        }

        .modal-header {
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .modal-header h3 {
            font-size: 17px;
            font-weight: 700;
        }

        .modal-body {
            background: #131417;
            padding: 14px;
            border-radius: 10px;
            border: 1px solid var(--border);
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .modal-body .file-name {
            font-size: 14px;
            font-weight: bold;
            color: #60a5fa;
            word-break: break-all;
        }

        .modal-body .file-meta {
            font-size: 12px;
            color: var(--text-muted);
        }

        .modal-actions {
            display: flex;
            gap: 10px;
        }

        .btn-modal {
            flex: 1;
            padding: 12px;
            border-radius: 10px;
            font-weight: 600;
            font-size: 14px;
            cursor: pointer;
            border: none;
            transition: all 0.2s ease;
        }

        .btn-modal-accept {
            background: var(--success);
            color: white;
        }

        .btn-modal-accept:hover {
            background: #059669;
        }

        .btn-modal-reject {
            background: #2b2d35;
            color: #e5e7eb;
        }

        .btn-modal-reject:hover {
            background: #374151;
        }

        footer {
            margin-top: auto;
            padding-top: 20px;
            text-align: center;
            font-size: 11px;
            color: var(--text-muted);
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="logo">
                <span>⚡ OpenDrop</span>
                <span class="badge">Web Portal</span>
            </div>
            <div style="font-size: 12px; color: var(--text-muted); display: flex; align-items: center; gap: 6px;">
                <span class="status-dot"></span> <span id="connectionStatus">Bağlı</span>
            </div>
        </header>

        <!-- Current Client Identity Card -->
        <div class="card" style="padding: 14px 18px;">
            <div class="device-info">
                <div class="device-avatar" id="myAvatar">📱</div>
                <div class="device-text">
                    <h3 id="myName">Cihazınız Tanımlanıyor...</h3>
                    <p id="mySub">Bu telefon ağda görünür durumdadır</p>
                </div>
            </div>
        </div>

        <!-- Target Peer Selection Card -->
        <div class="card">
            <div class="card-title">
                <span>🎯 Hedef Cihaz Seçin</span>
                <span style="font-size: 11px; color: var(--text-muted); font-weight: normal;" id="peerCountLabel">1 Cihaz Mevcut</span>
            </div>
            <div class="peer-selector-grid" id="peerGrid">
                <!-- Host PC card rendered dynamically -->
                <div class="peer-card active" id="peerCard-host" onclick="selectTarget('host')">
                    <div class="peer-left">
                        <span class="peer-icon">🖥️</span>
                        <div class="peer-meta">
                            <h4 id="hostDisplayName">Ana Bilgisayar (Host PC)</h4>
                            <span id="hostSub">OpenDrop Sunucusu</span>
                        </div>
                    </div>
                    <div class="radio-circle">
                        <div class="radio-dot"></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Send File Card -->
        <div class="card">
            <h3 class="card-title">📤 Dosya Gönder</h3>
            <div class="upload-zone" id="dropZone" onclick="document.getElementById('fileInput').click()">
                <div class="upload-icon">📁</div>
                <div class="upload-text" id="selectedFileName">Fotoğraf veya Dosya Seç</div>
                <div class="upload-sub">Dokunarak cihazınızdan dosya seçin</div>
            </div>
            <input type="file" id="fileInput" multiple onchange="handleFileSelect(event)">

            <div class="progress-box" id="progressBox">
                <div class="progress-header">
                    <span id="progressStatus">Gönderiliyor...</span>
                    <span id="progressPercent">0%</span>
                </div>
                <div class="progress-bar">
                    <div class="progress-fill" id="progressFill"></div>
                </div>
            </div>

            <button class="btn" id="sendBtn" onclick="startUpload()" disabled>
                🚀 Seçilen Dosyayı Gönder
            </button>
        </div>

        <!-- Incoming & Downloaded Files Card -->
        <div class="card">
            <h3 class="card-title">📥 Gelen ve Paylaşılan Dosyalar</h3>
            <div id="incomingList">
                <p style="font-size: 12px; color: var(--text-muted); text-align: center; padding: 12px;">
                    Henüz paylaşılan bir dosya yok.
                </p>
            </div>
        </div>

        <footer>
            OpenDrop — Yerel Ağ Dosya Paylaşımı (Telefonlar ve Bilgisayarlar Arası Eşler Arası İletişim)
        </footer>
    </div>

    <!-- Modal for Incoming File Approval -->
    <div class="modal-overlay" id="approvalModal">
        <div class="modal-box">
            <div class="modal-header">
                <span style="font-size: 26px;">📥</span>
                <h3>Gelen Dosya Transferi</h3>
            </div>
            <div class="modal-body">
                <div style="font-size: 12px; color: var(--text-muted);" id="modalSenderText">📱 Mobil Cihaz size dosya göndermek istiyor:</div>
                <div class="file-name" id="modalFileName">dosya.zip</div>
                <div class="file-meta" id="modalFileSize">0 MB</div>
            </div>
            <div class="modal-actions" id="modalActions">
                <button class="btn-modal btn-modal-reject" onclick="handleDecision(false)">❌ Reddet</button>
                <button class="btn-modal btn-modal-accept" onclick="handleDecision(true)">✅ Kabul Et</button>
            </div>
            <div id="modalLoading" style="display: none; text-align: center; font-size: 13px; color: var(--text-muted);">
                ⏳ Dosya alınıyor, lütfen bekleyin...
            </div>
        </div>
    </div>

    <script>
        let selectedFiles = [];
        let hostInfo = null;
        let selectedTargetId = "host";
        let knownPeers = [];
        let activeIncomingTransferId = null;
        let receivedHistory = [];

        // Unique persistent peer id for this browser session
        let peerId = localStorage.getItem("opendrop_peer_id");
        if (!peerId) {
            peerId = "web-" + Math.random().toString(36).substring(2, 10);
            localStorage.setItem("opendrop_peer_id", peerId);
        }

        function detectDeviceName() {
            const ua = navigator.userAgent;
            if (/android/i.test(ua)) return "Android Telefon";
            if (/iPhone/i.test(ua)) return "iPhone";
            if (/iPad/i.test(ua)) return "iPad";
            if (/Macintosh/i.test(ua)) return "Mac Tarayıcısı";
            if (/Windows/i.test(ua)) return "Windows Tarayıcısı";
            return "Mobil Cihaz";
        }

        const deviceName = detectDeviceName();
        document.getElementById("myName").textContent = deviceName;
        document.getElementById("mySub").textContent = "ID: " + peerId.substring(0, 10) + "... (Bağlı)";

        function formatBytes(bytes) {
            if (bytes === 0) return '0 B';
            const k = 1024;
            const sizes = ['B', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
        }

        function selectTarget(targetId) {
            selectedTargetId = targetId;
            document.querySelectorAll(".peer-card").forEach(el => el.classList.remove("active"));
            const targetEl = document.getElementById("peerCard-" + targetId);
            if (targetEl) targetEl.classList.add("active");
            updateSendButtonLabel();
        }

        function updateSendButtonLabel() {
            const sendBtn = document.getElementById("sendBtn");
            if (selectedTargetId === "host") {
                sendBtn.textContent = "🚀 Bilgisayara Gönder";
            } else {
                const targetPeer = knownPeers.find(p => p.peer_id === selectedTargetId);
                const name = targetPeer ? targetPeer.peer_name : "Seçilen Cihaz";
                sendBtn.textContent = "🚀 " + name + " Cihazına Gönder";
            }
        }

        function renderPeersList(peers, host) {
            knownPeers = peers || [];
            const grid = document.getElementById("peerGrid");
            const countLabel = document.getElementById("peerCountLabel");
            const totalDevices = knownPeers.length + 1; // peers + host
            countLabel.textContent = totalDevices + " Cihaz Mevcut";

            // Preserve host card
            const hostName = host ? host.device_name : "Ana Bilgisayar (Host PC)";
            const hostIp = host ? host.ip_address : "Yerel Ağ";
            document.getElementById("hostDisplayName").textContent = hostName;
            document.getElementById("hostSub").textContent = "OpenDrop Sunucusu (" + hostIp + ")";

            // Render other web peers (phones, tablets, browsers)
            let html = `
                <div class="peer-card ${selectedTargetId === 'host' ? 'active' : ''}" id="peerCard-host" onclick="selectTarget('host')">
                    <div class="peer-left">
                        <span class="peer-icon">🖥️</span>
                        <div class="peer-meta">
                            <h4>${hostName}</h4>
                            <span>OpenDrop Sunucusu (${hostIp})</span>
                        </div>
                    </div>
                    <div class="radio-circle">
                        <div class="radio-dot"></div>
                    </div>
                </div>
            `;

            knownPeers.forEach(peer => {
                const isSelected = selectedTargetId === peer.peer_id;
                html += `
                    <div class="peer-card ${isSelected ? 'active' : ''}" id="peerCard-${peer.peer_id}" onclick="selectTarget('${peer.peer_id}')">
                        <div class="peer-left">
                            <span class="peer-icon">📱</span>
                            <div class="peer-meta">
                                <h4>${peer.peer_name}</h4>
                                <span>Mobil Cihaz (${peer.ip_address})</span>
                            </div>
                        </div>
                        <div class="radio-circle">
                            <div class="radio-dot"></div>
                        </div>
                    </div>
                `;
            });

            grid.innerHTML = html;

            // If previously selected target disappeared, fallback to host
            if (selectedTargetId !== "host" && !knownPeers.some(p => p.peer_id === selectedTargetId)) {
                selectTarget("host");
            }
        }

        // Heartbeat sending & active peers/requests listener
        async function heartbeat() {
            try {
                const res = await fetch("/api/v1/web/peer", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        peer_id: peerId,
                        peer_name: deviceName,
                    })
                });

                if (res.ok) {
                    const data = await res.json();
                    document.getElementById("connectionStatus").textContent = "Bağlı";

                    // Update peers
                    renderPeersList(data.peers, data.host_info);

                    // Check for pending incoming requests from other phones
                    if (data.pending_requests && data.pending_requests.length > 0) {
                        showIncomingApproval(data.pending_requests[0]);
                    }

                    // Check for ready downloads
                    if (data.ready_downloads && data.ready_downloads.length > 0) {
                        handleReadyDownloads(data.ready_downloads);
                    }

                    // Check shared files from PC
                    if (data.shared_files && data.shared_files.length > 0) {
                        renderSharedFiles(data.shared_files);
                    }
                }
            } catch (err) {
                document.getElementById("connectionStatus").textContent = "Bağlantı Kesildi";
                console.debug("Heartbeat error:", err);
            }
        }

        function showIncomingApproval(req) {
            activeIncomingTransferId = req.transfer_id;
            document.getElementById("modalSenderText").textContent = req.sender_name + " size bir dosya göndermek istiyor:";
            document.getElementById("modalFileName").textContent = req.filename;
            document.getElementById("modalFileSize").textContent = formatBytes(req.size);
            document.getElementById("modalActions").style.display = "flex";
            document.getElementById("modalLoading").style.display = "none";
            document.getElementById("approvalModal").style.display = "flex";

            if (navigator.vibrate) {
                try { navigator.vibrate([100, 50, 100]); } catch (e) {}
            }
        }

        async function handleDecision(accepted) {
            if (!activeIncomingTransferId) return;
            const transferId = activeIncomingTransferId;

            if (accepted) {
                document.getElementById("modalActions").style.display = "none";
                document.getElementById("modalLoading").style.display = "block";
            } else {
                document.getElementById("approvalModal").style.display = "none";
                activeIncomingTransferId = null;
            }

            try {
                const res = await fetch("/api/v1/web/transfer/decision", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        transfer_id: transferId,
                        peer_id: peerId,
                        accepted: accepted
                    })
                });

                if (accepted) {
                    // Wait for sender to upload, then poll for READY
                    pollForReadyDownload(transferId);
                }
            } catch (err) {
                alert("İşlem hatası: " + err.message);
                document.getElementById("approvalModal").style.display = "none";
            }
        }

        async function pollForReadyDownload(transferId) {
            let attempts = 0;
            const interval = setInterval(async () => {
                attempts++;
                if (attempts > 120) { // 2 minutes timeout
                    clearInterval(interval);
                    document.getElementById("approvalModal").style.display = "none";
                    return;
                }

                try {
                    const res = await fetch("/api/v1/web/transfer/" + transferId + "/status");
                    if (res.ok) {
                        const data = await res.json();
                        if (data.status === "READY") {
                            clearInterval(interval);
                            document.getElementById("approvalModal").style.display = "none";
                            // Trigger download
                            triggerDownload(transferId, data.filename, data.size, data.sender_name);
                        } else if (data.status === "FAILED") {
                            clearInterval(interval);
                            document.getElementById("approvalModal").style.display = "none";
                            alert("Gönderici transferi tamamlayamadı.");
                        }
                    }
                } catch (e) {}
            }, 1000);
        }

        function handleReadyDownloads(downloads) {
            downloads.forEach(d => {
                triggerDownload(d.transfer_id, d.filename, d.size, d.sender_name);
            });
        }

        function triggerDownload(transferId, filename, size, senderName) {
            const downloadUrl = "/api/v1/web/transfer/download/" + transferId;

            // Add to UI incoming list
            addIncomingFileCard({
                file_id: transferId,
                filename: filename,
                size: size,
                sender: senderName,
                url: downloadUrl
            });

            // Automatically prompt browser download
            const a = document.createElement("a");
            a.href = downloadUrl;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        }

        function addIncomingFileCard(item) {
            if (receivedHistory.some(x => x.file_id === item.file_id)) return;
            receivedHistory.unshift(item);

            const list = document.getElementById("incomingList");
            const emptyNotice = list.querySelector("p");
            if (emptyNotice) emptyNotice.remove();

            const card = document.createElement("div");
            card.className = "incoming-item";
            card.innerHTML = `
                <div class="incoming-left">
                    <span style="font-size: 24px;">📄</span>
                    <div class="incoming-meta">
                        <h4>${item.filename}</h4>
                        <span>${formatBytes(item.size)} • ${item.sender || 'Mobil Cihaz'}</span>
                    </div>
                </div>
                <a href="${item.url}" class="btn-download" download="${item.filename}">İndir 📥</a>
            `;
            list.prepend(card);
        }

        function handleFileSelect(event) {
            const files = event.target.files;
            if (files.length > 0) {
                selectedFiles = Array.from(files);
                if (selectedFiles.length === 1) {
                    document.getElementById("selectedFileName").textContent = selectedFiles[0].name;
                } else {
                    document.getElementById("selectedFileName").textContent = selectedFiles.length + " dosya seçildi";
                }
                document.getElementById("sendBtn").disabled = false;
            }
        }

        async function computeSHA256(file) {
            if (window.crypto && window.crypto.subtle && window.isSecureContext) {
                try {
                    const buffer = await file.arrayBuffer();
                    const hashBuffer = await crypto.subtle.digest("SHA-256", buffer);
                    const hashArray = Array.from(new Uint8Array(hashBuffer));
                    return hashArray.map(b => b.toString(16).padStart(2, '0')).join('');
                } catch (e) {}
            }
            return "";
        }

        async function startUpload() {
            if (!selectedFiles.length) return;
            const sendBtn = document.getElementById("sendBtn");
            const progressBox = document.getElementById("progressBox");
            const progressFill = document.getElementById("progressFill");
            const progressPercent = document.getElementById("progressPercent");
            const progressStatus = document.getElementById("progressStatus");

            sendBtn.disabled = true;
            progressBox.style.display = "flex";

            for (let i = 0; i < selectedFiles.length; i++) {
                const file = selectedFiles[i];
                progressStatus.textContent = "Hazırlanıyor: " + file.name;
                progressPercent.textContent = "0%";
                progressFill.style.width = "0%";

                let fileHash = "";
                try { fileHash = await computeSHA256(file); } catch (e) {}

                if (selectedTargetId === "host") {
                    // Send to Host PC (Native OpenDrop Desktop App)
                    progressStatus.textContent = "Bilgisayardan onay bekleniyor...";
                    try {
                        const reqRes = await fetch("/api/v1/transfer/request", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                device_id: peerId,
                                device_name: deviceName,
                                filename: file.name,
                                size: file.size,
                                sha256: fileHash
                            })
                        });

                        if (!reqRes.ok) throw new Error("İstek zaman aşımına uğradı veya reddedildi");
                        const decision = await reqRes.json();
                        if (!decision.accepted || !decision.token) {
                            alert("Bilgisayar kullanıcısı transferi reddetti!");
                            continue;
                        }

                        // Upload file to PC
                        progressStatus.textContent = "Yükleniyor: " + file.name;
                        await uploadFileStream("/api/v1/transfer/" + decision.transfer_id, decision.token, file, progressFill, progressPercent);
                        progressStatus.textContent = "Tamamlandı: " + file.name;
                    } catch (err) {
                        alert("Transfer hatası: " + err.message);
                    }
                } else {
                    // Send to Another Phone / Web Peer via Relay
                    const targetPeer = knownPeers.find(p => p.peer_id === selectedTargetId);
                    const targetName = targetPeer ? targetPeer.peer_name : "Mobil Cihaz";

                    progressStatus.textContent = targetName + " cihazından onay bekleniyor...";

                    try {
                        const reqRes = await fetch("/api/v1/web/transfer/request", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                sender_id: peerId,
                                sender_name: deviceName,
                                target_id: selectedTargetId,
                                filename: file.name,
                                size: file.size,
                                sha256: fileHash
                            })
                        });

                        if (!reqRes.ok) throw new Error("İstek iletilemedi");
                        const reqData = await reqRes.json();
                        const transferId = reqData.transfer_id;

                        // Poll target decision (timeout 60 seconds)
                        const token = await waitForPeerDecision(transferId);
                        if (!token) {
                            alert(targetName + " transfer isteğini reddetti veya yanıt vermedi!");
                            continue;
                        }

                        // Stream upload to relay server
                        progressStatus.textContent = targetName + " için aktarılıyor...";
                        await uploadFileStream("/api/v1/web/transfer/upload/" + transferId + "?token=" + token, token, file, progressFill, progressPercent);

                        progressStatus.textContent = "✅ " + targetName + " cihazına aktarıldı!";
                    } catch (err) {
                        alert("Web transfer hatası: " + err.message);
                    }
                }
            }

            sendBtn.disabled = false;
            document.getElementById("selectedFileName").textContent = "Başka Dosya Seç";
            selectedFiles = [];
        }

        function waitForPeerDecision(transferId) {
            return new Promise((resolve) => {
                let attempts = 0;
                const interval = setInterval(async () => {
                    attempts++;
                    if (attempts > 60) {
                        clearInterval(interval);
                        resolve(null);
                        return;
                    }

                    try {
                        const res = await fetch("/api/v1/web/transfer/" + transferId + "/status");
                        if (res.ok) {
                            const data = await res.json();
                            if (data.status === "ACCEPTED" && data.token) {
                                clearInterval(interval);
                                resolve(data.token);
                            } else if (data.status === "REJECTED" || data.status === "FAILED") {
                                clearInterval(interval);
                                resolve(null);
                            }
                        }
                    } catch (e) {}
                }, 1000);
            });
        }

        function uploadFileStream(url, token, file, fillEl, textEl) {
            return new Promise((resolve, reject) => {
                const xhr = new XMLHttpRequest();
                xhr.open("POST", url);
                xhr.setRequestHeader("X-Transfer-Token", token);
                xhr.setRequestHeader("Content-Type", "application/octet-stream");

                xhr.upload.onprogress = (e) => {
                    if (e.lengthComputable) {
                        const pct = Math.round((e.loaded / e.total) * 100);
                        textEl.textContent = pct + "%";
                        fillEl.style.width = pct + "%";
                    }
                };

                xhr.onload = () => {
                    if (xhr.status === 200) resolve();
                    else reject(new Error("Yükleme sunucu hatası: " + xhr.statusText));
                };

                xhr.onerror = () => reject(new Error("Ağ hatası"));
                xhr.send(file);
            });
        }

        function renderSharedFiles(files) {
            files.forEach(f => {
                addIncomingFileCard({
                    file_id: f.file_id,
                    filename: f.filename,
                    size: f.size,
                    sender: "Ana Bilgisayar",
                    url: "/api/v1/web/download/" + f.file_id
                });
            });
        }

        // Clean departure notification
        function notifyDisconnect() {
            try {
                const payload = JSON.stringify({ peer_id: peerId });
                if (navigator.sendBeacon) {
                    navigator.sendBeacon("/api/v1/web/peer/disconnect", payload);
                } else {
                    fetch("/api/v1/web/peer/disconnect", { method: "POST", body: payload, keepalive: true });
                }
            } catch (e) {}
        }
        window.addEventListener("beforeunload", notifyDisconnect);
        window.addEventListener("pagehide", notifyDisconnect);

        // Start heartbeat & polling loop
        heartbeat();
        setInterval(heartbeat, 2000);
    </script>
</body>
</html>
"""
