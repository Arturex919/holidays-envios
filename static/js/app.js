// Holidays Envios - Premium JavaScript Controller (v2.0)

const state = {
    currentFile: null,
    contacts: [],
    campaignId: null,
    isSending: false,
    pollInterval: null,
    lastFailedCount: 0,
    activeView: 'dashboard'
};

const elements = {
    // Nav
    navItems: document.querySelectorAll('.nav-item'),
    navDashboard: document.getElementById('nav-dashboard'),
    navHistory: document.getElementById('nav-history'),
    navSettings: document.getElementById('nav-settings'),
    
    // Views
    dashboardView: document.getElementById('dashboard-view'),
    historyView: document.getElementById('history-view'),
    settingsView: document.getElementById('settings-view'),
    
    // Sidebar Status
    deviceStatusText: document.getElementById('device-status-text'),
    deviceIdText: document.getElementById('device-id-text'),
    adbPulse: document.getElementById('adb-pulse'),
    senderStatus: document.getElementById('sender-status'),
    senderStatusPill: document.getElementById('sender-status-pill'),
    
    // Dashboard Components
    uploadArea: document.getElementById('upload-area'),
    fileInput: document.getElementById('file-input'),
    fileInfo: document.getElementById('file-info'),
    fileName: document.getElementById('file-name'),
    clearFile: document.getElementById('clear-file'),
    body: document.getElementById('body'),
    charCount: document.getElementById('char-count'),
    previewBtn: document.getElementById('preview-btn'),
    previewSection: document.getElementById('preview-section'),
    validCount: document.getElementById('valid-count'),
    invalidCount: document.getElementById('invalid-count'),
    previewBody: document.getElementById('preview-body'),
    campaignName: document.getElementById('campaign-name'),
    sendBtn: document.getElementById('send-btn'),
    stopBtn: document.getElementById('stop-btn'),
    progressSection: document.getElementById('progress-section'),
    progressRing: document.getElementById('progress-ring'),
    progressText: document.getElementById('progress-text'),
    sentCount: document.getElementById('sent-count'),
    failedCount: document.getElementById('failed-count'),
    pendingCount: document.getElementById('pending-count'),
    resultsSection: document.getElementById('results-section'),
    resultsBody: document.getElementById('results-body'),
    filterBtns: document.querySelectorAll('.pill'),
    newCampaignBtn: document.getElementById('new-campaign-btn'),
    
    // History Components
    historyListBody: document.getElementById('history-list-body'),

    // Settings Components
    saveSettingsBtn: document.getElementById('save-settings-btn'),
    testAdbBtn: document.getElementById('test-adb-btn'),
    setMinDelay: document.getElementById('set-min-delay'),
    setMaxDelay: document.getElementById('set-max-delay'),
    setMaxHour: document.getElementById('set-max-hour'),
    setPauseEvery: document.getElementById('set-pause-every'),
    setPauseDuration: document.getElementById('set-pause-duration'),
    setAdbPath: document.getElementById('set-adb-path'),

    // Global
    loadingModal: document.getElementById('loading-modal'),
    loadingText: document.getElementById('loading-text'),
    toastContainer: document.getElementById('toast-container')
};

document.addEventListener('DOMContentLoaded', () => {
    init();
});

function init() {
    setupEventListeners();
    checkAppStatus();
    loadSettings();
    
    // El historial comienza bloqueado según orden del usuario
    elements.navHistory.classList.add('disabled');
    
    setInterval(checkAppStatus, 3000);
}

function setupEventListeners() {
    // Navigation
    elements.navDashboard.addEventListener('click', () => switchView('dashboard'));
    elements.navHistory.addEventListener('click', () => {
        if (!elements.navHistory.classList.contains('disabled')) {
            switchView('history');
            loadHistory();
        }
    });
    elements.navSettings.addEventListener('click', () => {
        switchView('settings');
        loadSettings();
    });

    // Dashboard Actions
    elements.uploadArea.addEventListener('click', () => elements.fileInput.click());
    elements.fileInput.addEventListener('change', (e) => e.target.files[0] && handleUpload(e.target.files[0]));
    elements.clearFile.addEventListener('click', resetFile);
    elements.body.addEventListener('input', () => elements.charCount.textContent = elements.body.value.length);
    elements.previewBtn.addEventListener('click', getPreview);
    elements.sendBtn.addEventListener('click', startCampaign);
    elements.stopBtn.addEventListener('click', stopCampaign);
    elements.newCampaignBtn.addEventListener('click', () => location.reload());
    
    // Settings Actions
    elements.saveSettingsBtn.addEventListener('click', saveSettings);
    elements.testAdbBtn.addEventListener('click', () => {
        showLoading("Probando conexión ADB...");
        checkAppStatus().then(() => {
            hideLoading();
            showToast("Estado actualizado", "info");
        });
    });

    // Table Filters
    elements.filterBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            elements.filterBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            // Filter logic
        });
    });
}

function switchView(viewId) {
    state.activeView = viewId;
    
    // Panels
    elements.dashboardView.classList.toggle('hidden', viewId !== 'dashboard');
    elements.historyView.classList.toggle('hidden', viewId !== 'history');
    elements.settingsView.classList.toggle('hidden', viewId !== 'settings');
    
    // Nav links
    elements.navItems.forEach(item => {
        const id = item.getAttribute('id');
        item.classList.toggle('active', id === `nav-${viewId}`);
    });
}

// Network Calls
async function loadSettings() {
    try {
        const res = await fetch('/api/settings');
        const data = await res.json();
        if (data.success) {
            const s = data.settings;
            elements.setMinDelay.value = s.min_delay || 2;
            elements.setMaxDelay.value = s.max_delay || 5;
            elements.setMaxHour.value = s.max_per_hour || 50;
            elements.setPauseEvery.value = s.pause_every || 20;
            elements.setPauseDuration.value = s.pause_duration || 300;
            elements.setAdbPath.value = s.adb_path || 'adb';
        }
    } catch (e) { showToast("Error cargando ajustes", "error"); }
}

async function saveSettings() {
    const s = {
        min_delay: elements.setMinDelay.value,
        max_delay: elements.setMaxDelay.value,
        max_per_hour: elements.setMaxHour.value,
        pause_every: elements.setPauseEvery.value,
        pause_duration: elements.setPauseDuration.value,
        adb_path: elements.setAdbPath.value
    };
    
    showLoading("Guardando ajustes...");
    try {
        const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(s)
        });
        const data = await res.json();
        if (data.success) {
            showToast("Ajustes actualizados correctamente", "success");
        }
    } catch (e) { showToast("Error al guardar", "error"); }
    finally { hideLoading(); }
}

async function loadHistory() {
    showLoading("Cargando historial...");
    try {
        const res = await fetch('/api/campaigns');
        const data = await res.json();
        if (data.success) {
            renderHistory(data.campaigns);
        }
    } catch (e) { showToast("Error cargando historial", "error"); }
    finally { hideLoading(); }
}

function renderHistory(campaigns) {
    elements.historyListBody.innerHTML = campaigns.map(c => `
        <tr>
            <td>${new Date(c.created_at).toLocaleDateString()}</td>
            <td><strong>${c.name}</strong></td>
            <td>${c.total_contacts}</td>
            <td class="success-text">${c.sent_count}</td>
            <td class="danger-text">${c.failed_count}</td>
            <td><span class="status-badge status-${c.status}">${c.status}</span></td>
            <td><button class="secondary-btn" style="padding: 4px 8px; font-size: 0.75rem;">Ver</button></td>
        </tr>
    `).join('');
}

async function checkAppStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        
        if (data.adb_connected && data.devices.length > 0) {
            elements.deviceStatusText.textContent = "Dispositivo Listo";
            elements.deviceIdText.textContent = data.devices[0].id;
            elements.adbPulse.className = "pulse-icon connected";
        } else {
            elements.deviceStatusText.textContent = "Sin dispositivo";
            elements.deviceIdText.textContent = "Conecta vía USB";
            elements.adbPulse.className = "pulse-icon";
        }
        
        if (data.sender_status.is_sending) {
            elements.senderStatus.textContent = "Campaña en curso";
            elements.senderStatusPill.style.borderColor = "var(--primary)";
            if (!state.isSending) resumePolling(data.sender_status.current_campaign);
        } else {
            elements.senderStatus.textContent = "Sistema Listo";
            elements.senderStatusPill.style.borderColor = "var(--border)";
        }
    } catch (e) {}
}

async function handleUpload(file) {
    showLoading("Subiendo audiencia...");
    const fd = new FormData();
    fd.append('file', file);
    
    try {
        const res = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (data.success) {
            state.currentFile = data.filepath;
            elements.fileName.textContent = file.name;
            elements.fileInfo.classList.remove('hidden');
            elements.uploadArea.classList.add('hidden');
            
            // DESBLOQUEAR HISTORIAL SEGUN PETICION USUARIO
            elements.navHistory.classList.remove('disabled');
            
            showToast("Audiencia cargada. Historial activado.", "success");
        } else {
            showToast(data.error, "error");
        }
    } catch (e) {
        showToast("Error de servidor", "error");
    } finally {
        hideLoading();
    }
}

async function getPreview() {
    const body = elements.body.value.trim();
    if (!state.currentFile || !body) return showToast("Faltan datos requeridos", "warning");
    
    showLoading("Verificando números...");
    try {
        const res = await fetch('/api/preview', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ body })
        });
        const data = await res.json();
        if (data.success) {
            renderPreview(data);
            elements.previewSection.classList.remove('hidden');
            showToast(`${data.valid_contacts} contactos válidos`, "info");
        }
    } finally {
        hideLoading();
    }
}

function renderPreview(data) {
    elements.validCount.textContent = data.valid_contacts;
    elements.invalidCount.textContent = data.invalid_contacts;
    elements.previewBody.innerHTML = data.contacts.slice(0, 10).map(c => `
        <tr><td>${c.phone}</td><td class="text-muted">${c.body.substring(0, 40)}...</td></tr>
    `).join('');
}

async function startCampaign() {
    const name = elements.campaignName.value.trim() || `Campaña ${new Date().toLocaleTimeString()}`;
    showLoading("Iniciando campaña...");
    
    try {
        const res = await fetch('/api/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name })
        });
        const data = await res.json();
        if (data.success) {
            state.campaignId = data.campaign_id;
            state.isSending = true;
            elements.sendBtn.classList.add('hidden');
            elements.stopBtn.classList.remove('hidden');
            elements.progressSection.classList.remove('hidden');
            startPolling();
            showToast("Campaña iniciada", "success");
        } else {
            showToast(data.error, "error");
        }
    } finally {
        hideLoading();
    }
}

async function stopCampaign() {
    showLoading("Deteniendo...");
    await fetch('/api/stop', { method: 'POST' });
    state.isSending = false;
    elements.sendBtn.classList.remove('hidden');
    elements.stopBtn.classList.add('hidden');
    hideLoading();
}

function startPolling() {
    if (state.pollInterval) clearInterval(state.pollInterval);
    state.pollInterval = setInterval(pollStats, 1000);
}

function resumePolling(id) {
    state.campaignId = id;
    state.isSending = true;
    startPolling();
}

async function pollStats() {
    if (!state.campaignId) return;
    try {
        const res = await fetch(`/api/stats/${state.campaignId}`);
        const data = await res.json();
        if (data.success) {
            updateDashboard(data);
            if (data.campaign.status === 'completed' || data.campaign.status === 'stopped') {
                clearInterval(state.pollInterval);
                state.isSending = false;
                elements.sendBtn.classList.remove('hidden');
                elements.stopBtn.classList.add('hidden');
                showToast("Proceso finalizado", data.campaign.status === 'completed' ? "success" : "warning");
            }
        }
    } catch (e) {
        clearInterval(state.pollInterval);
    }
}

function updateDashboard(data) {
    const { total, sent, failed, pending } = data.stats;
    const progress = Math.min(100, Math.round(((sent + failed) / total) * 100));
    
    const offset = 283 - (283 * progress / 100);
    elements.progressRing.style.strokeDashoffset = offset;
    elements.progressText.textContent = `${progress}%`;
    
    elements.sentCount.textContent = sent;
    elements.failedCount.textContent = failed;
    elements.pendingCount.textContent = pending;
    
    if (failed > state.lastFailedCount) {
        const newFails = failed - state.lastFailedCount;
        showToast(`${newFails} mensaje(s) fallaron. Se reintentarán al final.`, "error");
        state.lastFailedCount = failed;
    }
    
    elements.resultsSection.classList.remove('hidden');
    renderResults(data.messages.slice(0, 50));
}

function renderResults(messages) {
    elements.resultsBody.innerHTML = messages.map((m, i) => `
        <tr>
            <td>${i+1}</td>
            <td>${m.phone}</td>
            <td><span class="status-badge status-${m.status}">${m.status}</span></td>
            <td class="text-muted">${m.sent_at ? m.sent_at.split('T')[1].split('.')[0] : '-'}</td>
            <td class="text-muted">${m.error_message || 'OK'}</td>
        </tr>
    `).join('');
}

function showToast(msg, type = 'info') {
    const t = document.createElement('div');
    t.className = `toast ${type}`;
    t.innerHTML = `<span>${msg}</span>`;
    elements.toastContainer.appendChild(t);
    setTimeout(() => t.remove(), 4000);
}

function showLoading(txt) {
    elements.loadingText.textContent = txt;
    elements.loadingModal.classList.remove('hidden');
}

function hideLoading() {
    elements.loadingModal.classList.add('hidden');
}

function resetFile() {
    state.currentFile = null;
    elements.fileInfo.classList.add('hidden');
    elements.uploadArea.classList.remove('hidden');
    elements.fileInput.value = '';
    elements.navHistory.classList.add('disabled');
}