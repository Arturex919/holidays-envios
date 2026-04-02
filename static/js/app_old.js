// Holidays Envios - JavaScript Principal

// Estado global
const state = {
    currentFile: null,
    contacts: [],
    campaignId: null,
    isSending: false,
    pollInterval: null
};

// Elementos DOM
const elements = {
    // Upload
    uploadArea: document.getElementById('upload-area'),
    fileInput: document.getElementById('file-input'),
    fileInfo: document.getElementById('file-info'),
    fileName: document.getElementById('file-name'),
    clearFile: document.getElementById('clear-file'),

    // Mensaje
    subject: document.getElementById('subject'),
    body: document.getElementById('body'),
    charCount: document.getElementById('char-count'),
    previewBtn: document.getElementById('preview-btn'),

    // Preview
    previewSection: document.getElementById('preview-section'),
    validCount: document.getElementById('valid-count'),
    invalidCount: document.getElementById('invalid-count'),
    totalCount: document.getElementById('total-count'),
    previewBody: document.getElementById('preview-body'),
    errorsList: document.getElementById('errors-list'),
    errorsUl: document.getElementById('errors-ul'),

    // Envío
    sendSection: document.getElementById('send-section'),
    campaignName: document.getElementById('campaign-name'),
    sendBtn: document.getElementById('send-btn'),
    stopBtn: document.getElementById('stop-btn'),

    // Progreso
    progressSection: document.getElementById('progress-section'),
    progressFill: document.getElementById('progress-fill'),
    progressText: document.getElementById('progress-text'),
    sentCount: document.getElementById('sent-count'),
    failedCount: document.getElementById('failed-count'),
    pendingCount: document.getElementById('pending-count'),

    // Resultados
    resultsSection: document.getElementById('results-section'),
    resultsBody: document.getElementById('results-body'),
    filterBtns: document.querySelectorAll('.filter-btn'),
    newCampaignBtn: document.getElementById('new-campaign-btn'),

    // Estado
    deviceStatus: document.getElementById('device-status'),
    senderStatus: document.getElementById('sender-status'),

    // Modal
    loadingModal: document.getElementById('loading-modal'),
    loadingText: document.getElementById('loading-text'),

    // Toast
    toastContainer: document.getElementById('toast-container')
};

// Inicialización
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
    checkAdbStatus();
    setInterval(checkAdbStatus, 5000); // Verificar cada 5 segundos
});

// Configurar event listeners
function setupEventListeners() {
    // Upload
    elements.uploadArea.addEventListener('click', () => elements.fileInput.click());
    elements.fileInput.addEventListener('change', handleFileSelect);
    elements.uploadArea.addEventListener('dragover', handleDragOver);
    elements.uploadArea.addEventListener('dragleave', handleDragLeave);
    elements.uploadArea.addEventListener('drop', handleDrop);
    elements.clearFile.addEventListener('click', clearFile);

    // Mensaje
    elements.body.addEventListener('input', updateCharCount);
    elements.previewBtn.addEventListener('click', showPreview);

    // Envío
    elements.sendBtn.addEventListener('click', startSending);
    elements.stopBtn.addEventListener('click', stopSending);

    // Filtros
    elements.filterBtns.forEach(btn => {
        btn.addEventListener('click', () => filterResults(btn.dataset.filter));
    });

    // Nueva campaña
    elements.newCampaignBtn.addEventListener('click', resetApp);
}

// Verificar estado de ADB
async function checkAdbStatus() {
    try {
        const response = await fetch('/api/status');
        const data = await response.json();

        if (data.adb_connected) {
            elements.deviceStatus.textContent = data.devices.length > 0
                ? `Conectado (${data.devices[0].id})`
                : 'Conectado';
            elements.deviceStatus.className = 'status-value connected';
        } else {
            elements.deviceStatus.textContent = 'Desconectado';
            elements.deviceStatus.className = 'status-value disconnected';
        }

        if (data.sender_status.is_sending) {
            elements.senderStatus.textContent = 'Enviando...';
            elements.senderStatus.className = 'status-value sending';
        } else {
            elements.senderStatus.textContent = 'Listo';
            elements.senderStatus.className = 'status-value';
        }
    } catch (error) {
        elements.deviceStatus.textContent = 'Error de conexión';
        elements.deviceStatus.className = 'status-value disconnected';
    }
}

// Manejar arrastre de archivo
function handleDragOver(e) {
    e.preventDefault();
    elements.uploadArea.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('dragover');

    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

// Manejar selección de archivo
function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        handleFile(file);
    }
}

// Procesar archivo
async function handleFile(file) {
    showLoading('Subiendo archivo...');

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        hideLoading();

        if (data.success) {
            state.currentFile = data.filepath;
            elements.fileName.textContent = file.name;
            elements.fileInfo.style.display = 'flex';
            elements.uploadArea.style.display = 'none';
            showToast('Archivo cargado correctamente', 'success');
        } else {
            showToast(data.error, 'error');
        }
    } catch (error) {
        hideLoading();
        showToast('Error al subir archivo', 'error');
    }
}

// Limpiar archivo
function clearFile() {
    state.currentFile = null;
    state.contacts = [];
    elements.fileInput.value = '';
    elements.fileInfo.style.display = 'none';
    elements.uploadArea.style.display = 'block';
    elements.previewSection.style.display = 'none';
    elements.sendSection.style.display = 'none';
}

// Actualizar contador de caracteres
function updateCharCount() {
    const count = elements.body.value.length;
    elements.charCount.textContent = count;
}

// Mostrar vista previa
async function showPreview() {
    const body = elements.body.value.trim();
    const subject = elements.subject.value.trim();

    if (!state.currentFile) {
        showToast('Primero sube un archivo', 'warning');
        return;
    }

    if (!body) {
        showToast('Escribe el mensaje', 'warning');
        return;
    }

    showLoading('Procesando contactos...');

    try {
        const response = await fetch('/api/preview', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ subject, body })
        });

        const data = await response.json();
        hideLoading();

        if (data.success) {
            state.contacts = data.contacts;
            displayPreview(data);
            elements.previewSection.style.display = 'block';
            elements.sendSection.style.display = 'block';
            showToast(`${data.valid_contacts} contactos válidos`, 'success');
        } else {
            showToast(data.error, 'error');
        }
    } catch (error) {
        hideLoading();
        showToast('Error al procesar archivo', 'error');
    }
}

// Mostrar vista previa
function displayPreview(data) {
    elements.validCount.textContent = data.valid_contacts;
    elements.invalidCount.textContent = data.invalid_contacts;
    elements.totalCount.textContent = data.total_rows;

    // Mostrar primeros 50 contactos
    const preview = data.contacts.slice(0, 50);
    elements.previewBody.innerHTML = preview.map((contact, idx) => `
        <tr>
            <td>${idx + 1}</td>
            <td>${contact.phone}</td>
            <td>${contact.body.substring(0, 50)}${contact.body.length > 50 ? '...' : ''}</td>
        </tr>
    `).join('');

    // Mostrar errores
    if (data.errors && data.errors.length > 0) {
        elements.errorsList.style.display = 'block';
        elements.errorsUl.innerHTML = data.errors.slice(0, 10).map(err => `
            <li>Fila ${err.row}: ${err.phone} - ${err.error}</li>
        `).join('');
    } else {
        elements.errorsList.style.display = 'none';
    }
}

// Iniciar envío
async function startSending() {
    if (state.isSending) {
        showToast('Ya hay un envío en progreso', 'warning');
        return;
    }

    const campaignName = elements.campaignName.value.trim() || `Campaña ${new Date().toLocaleString()}`;

    showLoading('Iniciando envío...');

    try {
        const response = await fetch('/api/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: campaignName })
        });

        const data = await response.json();
        hideLoading();

        if (data.success) {
            state.campaignId = data.campaign_id;
            state.isSending = true;

            elements.sendBtn.style.display = 'none';
            elements.stopBtn.style.display = 'inline-block';
            elements.progressSection.style.display = 'block';

            showToast('Envío iniciado', 'success');

            // Iniciar polling de estado
            startStatusPolling();
        } else {
            showToast(data.error, 'error');
        }
    } catch (error) {
        hideLoading();
        showToast('Error al iniciar envío', 'error');
    }
}

// Detener envío
async function stopSending() {
    showLoading('Deteniendo envío...');

    try {
        const response = await fetch('/api/stop', { method: 'POST' });
        const data = await response.json();
        hideLoading();

        if (data.success) {
            state.isSending = false;
            elements.sendBtn.style.display = 'inline-block';
            elements.stopBtn.style.display = 'none';
            showToast('Envío detenido', 'warning');
            stopStatusPolling();
        }
    } catch (error) {
        hideLoading();
        showToast('Error al detener', 'error');
    }
}

// Iniciar polling de estado
function startStatusPolling() {
    state.pollInterval = setInterval(async () => {
        if (!state.campaignId) return;

        try {
            const response = await fetch(`/api/stats/${state.campaignId}`);
            const data = await response.json();

            if (data.success) {
                updateProgress(data.stats);
                updateResults(data.messages);

                // Si terminó
                if (data.campaign.status === 'completed' || data.campaign.status === 'stopped') {
                    stopStatusPolling();
                    state.isSending = false;
                    elements.sendBtn.style.display = 'inline-block';
                    elements.stopBtn.style.display = 'none';
                    elements.resultsSection.style.display = 'block';

                    if (data.campaign.status === 'completed') {
                        showToast('Envío completado', 'success');
                    }
                }
            }
        } catch (error) {
            console.error('Error polling:', error);
        }
    }, 1000);
}

// Detener polling
function stopStatusPolling() {
    if (state.pollInterval) {
        clearInterval(state.pollInterval);
        state.pollInterval = null;
    }
}

// Actualizar progreso
function updateProgress(stats) {
    const total = stats.total || 1;
    const sent = stats.sent || 0;
    const failed = stats.failed || 0;
    const pending = stats.pending || 0;
    const progress = ((sent + failed) / total) * 100;

    elements.progressFill.style.width = `${progress}%`;
    elements.progressText.textContent = `${Math.round(progress)}%`;

    elements.sentCount.textContent = sent;
    elements.failedCount.textContent = failed;
    elements.pendingCount.textContent = pending;
}

// Actualizar resultados
function updateResults(messages) {
    elements.resultsBody.innerHTML = messages.map((msg, idx) => `
        <tr>
            <td>${idx + 1}</td>
            <td>${msg.phone}</td>
            <td><span class="status-badge status-${msg.status}">${getStatusText(msg.status)}</span></td>
            <td>${msg.sent_at ? new Date(msg.sent_at).toLocaleString() : '-'}</td>
            <td>${msg.error_message || '-'}</td>
        </tr>
    `).join('');
}

// Obtener texto de estado
function getStatusText(status) {
    const texts = {
        'pending': 'Pendiente',
        'sent': 'Enviado',
        'failed': 'Fallido',
        'stopped': 'Detenido'
    };
    return texts[status] || status;
}

// Filtrar resultados
async function filterResults(filter) {
    // Actualizar botones activos
    elements.filterBtns.forEach(btn => btn.classList.remove('active'));
    event.target.classList.add('active');

    if (!state.campaignId) return;

    try {
        const response = await fetch(`/api/messages/${state.campaignId}?status=${filter}`);
        const data = await response.json();

        if (data.success) {
            updateResults(data.messages);
        }
    } catch (error) {
        showToast('Error al filtrar', 'error');
    }
}

// Resetear aplicación
function resetApp() {
    state.currentFile = null;
    state.contacts = [];
    state.campaignId = null;
    state.isSending = false;

    elements.fileInput.value = '';
    elements.subject.value = '';
    elements.body.value = '';
    elements.charCount.textContent = '0';

    elements.fileInfo.style.display = 'none';
    elements.uploadArea.style.display = 'block';
    elements.previewSection.style.display = 'none';
    elements.sendSection.style.display = 'none';
    elements.progressSection.style.display = 'none';
    elements.resultsSection.style.display = 'none';

    elements.sendBtn.style.display = 'inline-block';
    elements.stopBtn.style.display = 'none';

    showToast('Listo para nueva campaña', 'success');
}

// Mostrar loading
function showLoading(text) {
    elements.loadingText.textContent = text || 'Cargando...';
    elements.loadingModal.style.display = 'flex';
}

// Ocultar loading
function hideLoading() {
    elements.loadingModal.style.display = 'none';
}

// Mostrar toast
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;

    elements.toastContainer.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 3000);
}