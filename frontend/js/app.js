// frontend/js/app.js - Minimal Working Version

class ForensicApp {
    constructor() {
        this.apiUrl = 'http://localhost:8000';
        this.apiKey = localStorage.getItem('sentinel_api_key') || '';
    }

    init() {
        this.cacheDom();
        this.bindEvents();
        this.checkConnection();
        console.log('✅ Sentinel AI Client initialized');
    }

    cacheDom() {
        this.dom = {
            apiModal: document.getElementById('api-modal'),
            apiKeyInput: document.getElementById('api-key-input'),
            saveApiBtn: document.getElementById('save-api-btn'),
            eyeIcon: document.getElementById('eye-icon'),
            chatContainer: document.getElementById('chat-container'),
            userInput: document.getElementById('user-input'),
            sendBtn: document.getElementById('send-btn'),
            uploadZone: document.getElementById('upload-zone'),
            fileInput: document.getElementById('file-input'),
            typingIndicator: document.getElementById('typing-indicator')
        };
    }

    bindEvents() {
        // API Modal toggle
        document.querySelector('[onclick*="openApiModal"]')?.addEventListener('click', (e) => {
            e.preventDefault();
            this.openApiModal();
        });

        document.querySelector('[onclick*="closeApiModal"]')?.addEventListener('click', (e) => {
            e.preventDefault();
            this.closeApiModal();
        });

        // Close modal on outside click
        this.dom.apiModal?.addEventListener('click', (e) => {
            if (e.target === this.dom.apiModal) this.closeApiModal();
        });

        // Save API key
        this.dom.saveApiBtn?.addEventListener('click', () => this.saveApiKey());

        // Toggle password visibility
        document.querySelector('[onclick*="toggleApiKeyVisibility"]')?.addEventListener('click', (e) => {
            e.preventDefault();
            this.toggleApiKeyVisibility();
        });

        // Send message
        document.querySelector('form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.sendMessage();
        });

        // Enter key to send
        this.dom.userInput?.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        // File upload
        this.dom.uploadZone?.addEventListener('click', () => this.dom.fileInput?.click());
        this.dom.fileInput?.addEventListener('change', (e) => this.handleFileUpload(e));
    }

    async checkConnection() {
        try {
            const res = await fetch(`${this.apiUrl}/`);
            const data = await res.json();
            console.log('🔗 Backend connected:', data.status);
        } catch (err) {
            console.error('❌ Cannot connect to backend:', err);
            this.showToast('⚠️ Backend not connected. Start server with: uvicorn backend.main:app --port 8000', 'warning');
        }
    }

    openApiModal() {
        if (this.dom.apiModal) {
            this.dom.apiModal.classList.remove('hidden');
            this.dom.apiModal.classList.add('flex');
            this.dom.apiKeyInput?.focus();
            if (this.apiKey) this.dom.apiKeyInput.value = this.apiKey;
        }
    }

    closeApiModal() {
        if (this.dom.apiModal) {
            this.dom.apiModal.classList.add('hidden');
            this.dom.apiModal.classList.remove('flex');
        }
    }

    toggleApiKeyVisibility() {
        if (this.dom.apiKeyInput && this.dom.eyeIcon) {
            const isPassword = this.dom.apiKeyInput.type === 'password';
            this.dom.apiKeyInput.type = isPassword ? 'text' : 'password';
            this.dom.eyeIcon.className = isPassword ? 'fa-solid fa-eye-slash' : 'fa-solid fa-eye';
        }
    }

    async saveApiKey() {
        const key = this.dom.apiKeyInput?.value.trim();
        if (!key) {
            this.showToast('Please enter an API key', 'warning');
            return;
        }

        try {
            // Save to backend
            const res = await fetch(`${this.apiUrl}/set-api-key`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ api_key: key })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Failed to save key');
            }

            // Save locally
            this.apiKey = key;
            localStorage.setItem('sentinel_api_key', key);

            this.closeApiModal();
            this.showToast('✅ API key saved successfully', 'success');

        } catch (err) {
            console.error('Save error:', err);
            this.showToast(`❌ ${err.message}`, 'error');
        }
    }

    async sendMessage() {
        const message = this.dom.userInput?.value.trim();
        if (!message || !this.apiKey) {
            if (!this.apiKey) this.openApiModal();
            return;
        }

        // Add user message
        this.addMessage('user', message);
        this.dom.userInput.value = '';

        // Show typing
        this.dom.typingIndicator?.classList.remove('hidden');

        try {
            const res = await fetch(`${this.apiUrl}/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message, api_key: this.apiKey })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Request failed');
            }

            const data = await res.json();
            this.addMessage('ai', data.response);

        } catch (err) {
            console.error('Chat error:', err);
            this.addMessage('ai', `❌ Error: ${err.message}`);
        } finally {
            this.dom.typingIndicator?.classList.add('hidden');
        }
    }

    addMessage(role, content) {
        if (!this.dom.chatContainer) return;

        const isUser = role === 'user';
        const div = document.createElement('div');
        div.className = `flex gap-4 ${isUser ? 'flex-row-reverse' : ''} animate-fade-in`;

        const avatar = isUser
            ? `<div class="w-9 h-9 rounded-xl bg-slate-700 flex items-center justify-center flex-shrink-0"><i class="fa-solid fa-user text-slate-300 text-xs"></i></div>`
            : `<div class="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center flex-shrink-0"><i class="fa-solid fa-robot text-white text-xs"></i></div>`;

        const bubbleClass = isUser 
            ? 'bg-slate-700 text-white rounded-2xl rounded-tr-none' 
            : 'bg-slate-800 text-slate-200 rounded-2xl rounded-tl-none border border-slate-700';

        div.innerHTML = `
            ${avatar}
            <div class="${bubbleClass} p-4 max-w-2xl">
                <div class="text-sm whitespace-pre-wrap">${this.escapeHtml(content)}</div>
                <div class="text-xs opacity-60 mt-2 text-right">${new Date().toLocaleTimeString()}</div>
            </div>
        `;

        this.dom.chatContainer.appendChild(div);
        this.dom.chatContainer.scrollTop = this.dom.chatContainer.scrollHeight;
    }

    async handleFileUpload(event) {
        const file = event.target.files?.[0];
        if (!file) return;

        const formData = new FormData();
        formData.append('file', file);

        try {
            const res = await fetch(`${this.apiUrl}/upload`, {
                method: 'POST',
                body: formData
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Upload failed');
            }

            const data = await res.json();
            this.showToast(`✅ ${data.filename} uploaded (${data.row_count} records)`, 'success');
            this.addMessage('system', `📁 Loaded: ${data.filename}`);

        } catch (err) {
            console.error('Upload error:', err);
            this.showToast(`❌ ${err.message}`, 'error');
        }
    }

    showToast(message, type = 'info') {
        // Simple toast - you can enhance this later
        console.log(`[${type.toUpperCase()}] ${message}`);
        alert(`${type.toUpperCase()}: ${message}`);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.app = new ForensicApp();
    window.app.init();
});