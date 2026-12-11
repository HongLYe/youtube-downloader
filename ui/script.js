// ===========================================================================
// YouTube Audio Downloader — Frontend
// ===========================================================================
let currentFormat = 'm4a';
let downloadOptions = { cover: true, metadata: true };
let darkMode = false;

/* History search/filter state (Milestone 2 #16) */
let allHistory = [];
let historyQuery = '';
let historyFormat = 'all';
let historyDebounceTimer = null;

// Escape HTML to prevent XSS from user-controlled data (titles, authors, etc.)
function escapeHtml(str) {
    if (str == null) return '';
    const div = document.createElement('div');
    div.textContent = String(str);
    return div.innerHTML;
}

// Return an `` for a local SVG icon (offline, no CDN). Class names mirror
// the old FontAwesome names (e.g. 'download', 'search', 'circle-notch spin').
function icon(name) {
    return `<img src="icons/${name}.svg" class="icon" alt="">`;
}

// ============================================================================
// Consistent empty / loading / error states (Milestone 2 #18)
// ============================================================================

function showEmptyState(container, message) {
    if (!container) return;
    container.innerHTML = `
        <div class="empty-state">${icon('clock-rotate-left')}<p>${escapeHtml(message)}</p></div>
    `;
}

function showLoadingState(container) {
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">${icon('circle-notch spin')}<p>Loading...</p></div>
    `;
}

function showErrorState(container, message, onRetry) {
    if (!container) return;
    const retry = onRetry ? `<div class="state-action" onclick="${onRetry}">Try again</div>` : '';
    container.innerHTML = `
        <div class="error-state">${icon('exclamation-circle')}
            <p>${escapeHtml(message)}</p>${retry}
        </div>
    `;
}

// Sanitize a URL for safe use in CSS url() — only allow http/https/data schemes
function safeThumbnailUrl(url) {
    if (!url) return '';
    try {
        const u = new URL(url);
        if (u.protocol !== 'http:' && u.protocol !== 'https:' && u.protocol !== 'data:') return '';
        return u.href;
    } catch (e) {
        return '';
    }
}

// ===========================================================================
// Appearance (Light / Dark / System)
// Persisted in settings.json via the same get_settings/save_settings API
// used for the other preferences. localStorage is only a same-session
// fallback for when the app is previewed outside pywebview (e.g. a browser).
// ===========================================================================
function applyTheme(theme, persist) {
    // theme: 'light' | 'dark' | 'system'
    if (persist === undefined) persist = true;

    if (theme === 'light' || theme === 'dark') {
        document.documentElement.setAttribute('data-theme', theme);
    } else {
        document.documentElement.removeAttribute('data-theme');
        theme = 'system';
    }

    try { localStorage.setItem('theme-preference', theme); } catch (e) {}

    document.querySelectorAll('.theme-option').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-theme-value') === theme);
    });

    if (persist) persistTheme(theme);
}

function persistTheme(theme) {
    if (!window.pywebview) return;
    // Read the current settings.json first and merge, so we never clobber
    // unrelated fields (download_folder, total_downloads, etc.) that aren't
    // part of this picker.
    window.pywebview.api.get_settings().then(s => {
        s = s || {};
        s.theme = theme;
        window.pywebview.api.save_settings(s);
    }).catch(() => {
        window.pywebview.api.save_settings({ theme: theme });
    });
}

function loadThemePreference() {
    // Same-session/offline fallback so there's no flash before pywebview
    // is ready; loadSettings() will override this with the saved JSON value.
    let saved = 'system';
    try { saved = localStorage.getItem('theme-preference') || 'system'; } catch (e) {}
    applyTheme(saved, false);
}

function initializeThemePicker() {
    document.querySelectorAll('.theme-option').forEach(btn => {
        btn.addEventListener('click', () => {
            applyTheme(btn.getAttribute('data-theme-value'), true);
        });
    });
    loadThemePreference();
}

function detectDarkMode() {
    darkMode = window.matchMedia('(prefers-color-scheme: dark)').matches;
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', detectDarkMode);
}

document.addEventListener('DOMContentLoaded', () => {
    detectDarkMode();
    initializeNavigation();
    initializeOptionSelection();
    initializeEventListeners();
    initializePlaylistSection(); // Initialize the new playlist tab
    initializeThemePicker();
    
    if (window.pywebview) {
        initApp();
    } else {
        window.addEventListener('pywebviewready', initApp);
    }
});

function initApp() {
    loadSettings();
    updateDownloadStats();
    loadDownloadHistory();
    updateStorageFooter();
}

// ===========================================================================
// Navigation
// ===========================================================================
function initializeNavigation() {
    const navItems = document.querySelectorAll('.nav-item');
    const sections = document.querySelectorAll('.section');
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const target = item.getAttribute('data-section');
            navItems.forEach(n => n.classList.remove('active'));
            item.classList.add('active');
            sections.forEach(s => s.classList.toggle('active', s.id === target));

            const titleEl = document.getElementById('toolbar-title');
            const labels = {
                'download-section': 'Download Audio',
                'playlist-section': 'Playlist Download',
                'history-section': 'Download History',
                'preferences-section': 'Preferences',
                'folder-section': 'Download Folder',
                'about-section': 'About',
            };
            if (titleEl && labels[target]) titleEl.textContent = labels[target];

            if (target === 'history-section') loadDownloadHistory();
            if (target === 'preferences-section') loadSettings();
            if (target === 'folder-section') loadSettings();
            if (target === 'download-section') updateStorageFooter();
        });
    });
}

// ===========================================================================
// Option cards
// ===========================================================================
function initializeOptionSelection() {
    document.querySelectorAll('.option-card').forEach(card => {
        card.addEventListener('click', () => {
            const fmt = card.getAttribute('data-format');
            const opt = card.getAttribute('data-option');
            if (fmt) {
                document.querySelectorAll('.option-card[data-format]').forEach(c => c.classList.remove('selected'));
                card.classList.add('selected');
                currentFormat = fmt;
                saveSettings();
            } else if (opt) {
                card.classList.toggle('selected');
                downloadOptions[opt] = card.classList.contains('selected');
                saveSettings();
            }
        });
    });
}

// ===========================================================================
// Event listeners
// ===========================================================================
function initializeEventListeners() {
    // Paste button (Single)
    document.getElementById('paste-btn')?.addEventListener('click', async () => {
        try {
            const text = (await navigator.clipboard.readText()).trim();
            document.getElementById('url-input').value = text;
            if (isValidYouTubeUrl(text)) fetchVideoInfo(text);
            toast('Pasted from clipboard', 'success');
        } catch {
            toast('Unable to read clipboard', 'error');
        }
    });

    // URL input (Single)
    document.getElementById('url-input')?.addEventListener('input', function () {
        const url = this.value.trim();
        if (isValidYouTubeUrl(url)) {
            fetchVideoInfo(url);
        } else {
            hideVideoPreview();
        }
    });

    // Download button (Single)
    document.getElementById('download-btn')?.addEventListener('click', () => {
        const url = document.getElementById('url-input').value.trim();
        if (!url) return toast('Please enter a YouTube URL', 'error');
        if (!isValidYouTubeUrl(url)) return toast('Please enter a valid YouTube URL', 'error');
        startDownload(url, currentFormat, downloadOptions);
    });

    // Change folder button
    document.addEventListener('click', e => {
        if (e.target.closest('#change-folder-btn') && window.pywebview) {
            window.pywebview.api.change_download_folder().then(r => {
                if (r.success) {
                    document.getElementById('download-folder-path').textContent = r.folder;
                    toast('Download folder updated', 'success');
                } else {
                    toast('Could not change folder: ' + r.error, 'error');
                }
            });
        }
    });

    // Clear history button
    document.addEventListener('click', e => {
        if (e.target.closest('#clear-history-btn') && confirm('Clear all download history?')) {
            if (window.pywebview) {
                window.pywebview.api.clear_download_history().then(() => {
                    loadDownloadHistory();
                    updateDownloadStats();
                    updateStorageFooter();
                    toast('History cleared', 'success');
                });
            }
        }
    });

    // History search input (debounced)
    document.addEventListener('input', e => {
        if (e.target.matches('#history-search')) {
            filterHistory(e.target.value);
        }
    });

    // History filter chips
    document.addEventListener('click', e => {
        const chip = e.target.closest('.filter-chip');
        if (!chip) return;
        historyFormat = chip.getAttribute('data-format') || 'all';
        updateFilterChips();
        renderHistory();
    });
}

// ===========================================================================
// Playlist Functions
// ===========================================================================
function initializePlaylistSection() {
    document.getElementById('playlist-paste-btn')?.addEventListener('click', async () => {
        try {
            const text = (await navigator.clipboard.readText()).trim();
            document.getElementById('playlist-url-input').value = text;
            if (isValidYouTubeUrl(text)) fetchPlaylistInfo(text);
            toast('Pasted from clipboard', 'success');
        } catch { toast('Unable to read clipboard', 'error'); }
    });

    document.getElementById('playlist-url-input')?.addEventListener('input', function () {
        const url = this.value.trim();
        if (isValidYouTubeUrl(url)) fetchPlaylistInfo(url);
        else hidePlaylistPreview();
    });

    document.getElementById('playlist-download-btn')?.addEventListener('click', () => {
        const url = document.getElementById('playlist-url-input').value.trim();
        if (!url) return toast('Please enter a playlist URL', 'error');
        if (!isValidYouTubeUrl(url)) return toast('Please enter a valid YouTube URL', 'error');
        startPlaylistDownload(url, currentFormat, downloadOptions);
    });
}

function fetchPlaylistInfo(url) {
    if (!window.pywebview) return;
    window.pywebview.api.get_video_info(url.trim()).then(info => {
        if (info.success) displayPlaylistInfo(info.data);
        else { toast('Could not fetch playlist info: ' + info.error, 'error'); hidePlaylistPreview(); }
    }).catch(() => { toast('Error fetching playlist info', 'error'); hidePlaylistPreview(); });
}

function displayPlaylistInfo(p) {
    const preview = document.getElementById('playlist-preview-card');
    const thumb = document.getElementById('playlist-thumbnail');
    const title = document.getElementById('playlist-title');
    const author = document.getElementById('playlist-author');
    const count = document.getElementById('playlist-count');
    
    if (!preview) return;
    if (p.thumbnail) { thumb.style.backgroundImage = `url('${safeThumbnailUrl(p.thumbnail)}')`; thumb.innerHTML = ''; } 
    else { thumb.style.backgroundImage = ''; thumb.innerHTML = icon('list'); }
    if (title) title.textContent = p.title || 'Unknown Playlist';
    if (author) { author.innerHTML = icon('user'); author.insertAdjacentText('beforeend', ' By: ' + escapeHtml(p.author || 'Unknown')); }
    if (count) count.textContent = `${escapeHtml(p.video_count || 0)} videos`;
    preview.style.display = 'block';
}

function hidePlaylistPreview() {
    const p = document.getElementById('playlist-preview-card');
    if (p) p.style.display = 'none';
}

function startPlaylistDownload(url, format, options) {
    const btn = document.getElementById('playlist-download-btn');
    const card = document.getElementById('playlist-progress-card');
    if (!btn || !card) return;
    
    card.style.display = 'block';
    btn.innerHTML = icon('circle-notch spin') + ' Downloading...';
    btn.classList.add('downloading');
    btn.disabled = true;
    updatePlaylistProgress(0, 'Starting...', 'Preparing to download playlist...');

    if (window.pywebview?.api?.download_audio) {
        window.pywebview.api.download_audio(url.trim(), format, options).then(r => {
            if (!r.success) { toast('Download failed: ' + r.error, 'error'); resetPlaylistDownloadButton(); }
        }).catch(() => { toast('Download error', 'error'); resetPlaylistDownloadButton(); });
    }
}

function updatePlaylistProgress(percent, status, details) {
    const bar = document.getElementById('playlist-progress-bar');
    const pctEl = document.getElementById('playlist-progress-percent');
    const lblEl = document.getElementById('playlist-progress-label');
    const detEl = document.getElementById('playlist-progress-details');
    if (bar) bar.style.width = `${Math.min(percent, 100)}%`;
    if (pctEl) pctEl.textContent = `${Math.round(Math.min(percent, 100))}%`;
    if (lblEl) lblEl.textContent = status;
    if (detEl) detEl.textContent = details;
}

function resetPlaylistDownloadButton() {
    const btn = document.getElementById('playlist-download-btn');
    if (!btn) return;
    btn.innerHTML = icon('download') + ' Download Playlist';
    btn.classList.remove('downloading');
    btn.disabled = false;
}

// ===========================================================================
// URL validation
// ===========================================================================
function isValidYouTubeUrl(url) {
    if (!url) return false;
    const trimmed = url.trim();
    
    // Updated regex: 
    // 1. Properly escapes slashes (\/) to prevent JS syntax errors.
    // 2. Makes the path (watch?v=, etc.) optional to support youtu.be/VIDEO_ID.
    // 3. Matches exactly 11 characters for the video ID, safely ignoring trailing ?si=... parameters.
    const hasVideo = /^(https?:\/\/)?(www\.|m\.)?(youtube\.com|youtu\.be|music\.youtube\.com)\/(watch\?v=|embed\/|v\/|shorts\/)?[a-zA-Z0-9_-]{11}/.test(trimmed);
    
    const hasPlaylist = /^(https?:\/\/)?((www|music)\.)?youtube\.com\/playlist\?list=[A-Za-z0-9_-]+/.test(trimmed);
    const hasListParam = /[?&]list=[A-Za-z0-9_-]+/.test(trimmed);
    
    return hasVideo || hasPlaylist || (/(youtube\.com|music\.youtube\.com)/.test(trimmed) && hasListParam);
}

// ===========================================================================
// Video info
// ===========================================================================
function fetchVideoInfo(url) {
    if (!window.pywebview) return;
    const cleanUrl = url.trim();
    window.pywebview.api.get_video_info(cleanUrl).then(info => {
        if (info.success) displayVideoInfo(info.data);
        else { toast('Could not fetch video info: ' + info.error, 'error'); hideVideoPreview(); }
    }).catch(() => { toast('Error fetching video info', 'error'); hideVideoPreview(); });
}

function displayVideoInfo(v) {
    const preview = document.getElementById('video-preview-card');
    const thumb = document.getElementById('video-thumbnail');
    const title = document.getElementById('video-title');
    const author = document.getElementById('video-author');
    const duration = document.getElementById('video-duration');
    const date = document.getElementById('video-date');
    const description = document.getElementById('video-description');
    if (!preview) return;

    if (v.thumbnail) { thumb.style.backgroundImage = `url('${safeThumbnailUrl(v.thumbnail)}')`; thumb.innerHTML = ''; } 
    else { thumb.style.backgroundImage = ''; thumb.innerHTML = icon('youtube'); }

    if (title) title.textContent = v.title || 'Unknown Title';
    if (author) { author.innerHTML = icon(v.is_playlist ? 'list' : 'user'); author.insertAdjacentText('beforeend', ' ' + escapeHtml(label) + ': ' + escapeHtml(v.author || 'Unknown')); }
    if (duration) duration.textContent = escapeHtml(v.duration || 'Unknown');
    if (date) date.textContent = escapeHtml(v.upload_date || 'Unknown');
    if (description) description.textContent = v.description || 'No description available';

    preview.style.display = 'block';
}

function hideVideoPreview() {
    const p = document.getElementById('video-preview-card');
    if (p) p.style.display = 'none';
}

// ===========================================================================
// Download
// ===========================================================================
function startDownload(url, format, options) {
    const btn = document.getElementById('download-btn');
    const card = document.getElementById('progress-card');
    if (!btn || !card) return;
    const cleanUrl = url.trim();
    if (!cleanUrl) return toast('Please enter a YouTube URL', 'error');

    card.style.display = 'block';
    btn.innerHTML = icon('circle-notch spin') + ' Downloading&#x2026;';
    btn.classList.add('downloading');
    btn.disabled = true;

    updateProgress(0, 'Starting&#x2026;', 'Speed: 0 KB/s | Downloaded: 0 KB / 0 KB | ETA: --:--');

    if (window.pywebview?.api?.download_audio) {
        window.pywebview.api.download_audio(cleanUrl, format, options).then(r => {
            if (!r.success) { toast('Download failed: ' + r.error, 'error'); resetDownloadButton(); }
        }).catch(() => { toast('Download error', 'error'); resetDownloadButton(); });
    } else {
        toast('App is still loading, please try again', 'error');
        resetDownloadButton();
    }
}

function updateProgress(percent, status, details) {
    const bar = document.getElementById('progress-bar');
    const pctEl = document.getElementById('progress-percent');
    const lblEl = document.getElementById('progress-label');
    const detEl = document.getElementById('progress-details');
    if (bar) bar.style.width = `${Math.min(percent, 100)}%`;
    if (pctEl) pctEl.textContent = `${Math.round(Math.min(percent, 100))}%`;
    if (lblEl) lblEl.textContent = status;
    if (detEl) detEl.textContent = details;
}

function addToHistory(downloadData) {
    loadDownloadHistory();
    updateDownloadStats();
    updateStorageFooter();
    resetDownloadButton();
    resetPlaylistDownloadButton();
}

function onDownloadComplete(message, downloadData) {
    showSuccess(message);
    addToHistory(downloadData);
    updateProgress(100, 'Download completed!', 'Speed: 0 KB/s | Downloaded: Complete | ETA: 00:00');
}

function onDownloadFailed(message) {
    showError(message);
    updateProgress(0, 'Download failed', 'Speed: 0 KB/s | Downloaded: 0 KB / 0 KB | ETA: --:--');
}

function resetDownloadButton() {
    const btn = document.getElementById('download-btn');
    if (!btn) return;
    btn.innerHTML = icon('download') + ' Download Audio';
    btn.classList.remove('downloading');
    btn.disabled = false;
}

// ===========================================================================
// Stats & History
// ===========================================================================
function updateDownloadStats() {
    if (!window.pywebview) return;
    window.pywebview.api.get_download_stats().then(stats => {
        if (document.getElementById('total-downloads')) document.getElementById('total-downloads').textContent = stats.total_downloads;
        if (document.getElementById('storage-used')) document.getElementById('storage-used').textContent = stats.storage_used;
        if (document.getElementById('last-download')) document.getElementById('last-download').textContent = stats.last_download;
    });
}

function updateStorageFooter() {
    if (!window.pywebview) return;
    window.pywebview.api.get_download_stats().then(stats => {
        const el = document.getElementById('status-storage');
        if (el) el.textContent = `${stats.total_downloads} items · ${stats.storage_used}`;
    });
}

function loadDownloadHistory() {
    if (!window.pywebview) return;
    window.pywebview.api.get_download_history().then(history => {
        allHistory = history || [];
        historyQuery = '';
        historyFormat = 'all';
        updateFilterChips();
        const searchInput = document.getElementById('history-search');
        if (searchInput) searchInput.value = '';
        renderHistory();
    }).catch(() => {});
}

function renderHistory() {
    const filtered = allHistory.filter(item => {
        const matchQuery = historyQuery === '' ||
            String(item.title || '').toLowerCase().includes(historyQuery) ||
            String(item.author || '').toLowerCase().includes(historyQuery);
        const matchFormat = historyFormat === 'all' || String(item.format || '').toLowerCase() === historyFormat;
        return matchQuery && matchFormat;
    });
    displayDownloadHistory(filtered);
}

function updateFilterChips() {
    document.querySelectorAll('.filter-chip').forEach(chip => {
        chip.classList.toggle('active', chip.getAttribute('data-format') === historyFormat);
    });
}

function filterHistory(query) {
    historyQuery = String(query || '').toLowerCase();
    if (historyDebounceTimer) clearTimeout(historyDebounceTimer);
    historyDebounceTimer = setTimeout(renderHistory, 150);
}

function displayDownloadHistory(history) {
    const list = document.getElementById('history-list');
    if (!list) return;
    if (!history || history.length === 0) {
        showEmptyState(list, 'No downloads yet');
        return;
    }
    list.innerHTML = history.map(item => {
        const safeTitle = escapeHtml(item.title || 'Unknown');
        const safeThumb = safeThumbnailUrl(item.thumbnail);
        const safeDuration = escapeHtml(item.duration || 'Unknown');
        const safeFormat = escapeHtml(item.format || 'm4a');
        const safeSize = escapeHtml(item.size || 'Unknown');
        const safeTimestamp = escapeHtml(item.timestamp || 'Unknown');
        const safeFilePath = (item.file_path || '').replace(/'/g, "\\'");
        const safeUrl = (item.url || '').replace(/'/g, "\\'");
        return `
            <div class="history-item">
                <div class="history-thumb" style="${safeThumb ? `background-image:url('${safeThumb}')` : ''}">
                    ${!safeThumb ? icon('music') : ''}
                </div>
                <div class="history-info">
                    <div class="history-title">${safeTitle}</div>
                    <div class="history-details">
                        ${safeDuration} · ${safeFormat.toUpperCase()} · ${safeSize} · ${safeTimestamp}
                    </div>
                </div>
                <div class="history-actions">
                    <button class="history-btn" onclick="redownload(this, '${safeUrl}', '${safeFormat}')" title="Re-download">
                        ${icon('download')}
                    </button>
                    <button class="history-btn" onclick="playAudio('${safeFilePath}')" title="Play">
                        ${icon('play')}
                    </button>
                    <button class="history-btn" onclick="showInFolder('${safeFilePath}')" title="Show in folder">
                        ${icon('folder-open')}
                    </button>
                </div>
            </div>
        `;
    }).join('');
}

// ===========================================================================
// Settings
// ===========================================================================
function loadSettings() {
    if (!window.pywebview) return;
    window.pywebview.api.get_settings().then(s => {
        if (s.theme === 'light' || s.theme === 'dark' || s.theme === 'system') {
            applyTheme(s.theme, false); // false = just sync UI, don't re-save
        }
        if (document.getElementById('auto-start')) document.getElementById('auto-start').checked = s.auto_start !== false;
        if (document.getElementById('download-cover')) document.getElementById('download-cover').checked = s.download_cover !== false;
        if (document.getElementById('add-metadata')) document.getElementById('add-metadata').checked = s.add_metadata !== false;
        if (document.getElementById('high-quality')) document.getElementById('high-quality').checked = s.high_quality || false;
        if (document.getElementById('organize-files')) document.getElementById('organize-files').checked = s.organize_files !== false;
        if (s.download_folder && document.getElementById('download-folder-path')) document.getElementById('download-folder-path').textContent = s.download_folder;
        
        document.querySelectorAll('.option-card[data-format]').forEach(c => {
            c.classList.toggle('selected', c.getAttribute('data-format') === currentFormat);
        });
        ['cover', 'metadata'].forEach(opt => {
            const card = document.querySelector(`.option-card[data-option="${opt}"]`);
            if (card) card.classList.toggle('selected', s[`download_${opt}`] !== false);
        });
    });
}

function saveSettings() {
    const s = {
        auto_start: document.getElementById('auto-start')?.checked ?? true,
        download_cover: document.getElementById('download-cover')?.checked ?? true,
        add_metadata: document.getElementById('add-metadata')?.checked ?? true,
        high_quality: document.getElementById('high-quality')?.checked ?? false,
        organize_files: document.getElementById('organize-files')?.checked ?? true,
    };
    if (window.pywebview) window.pywebview.api.save_settings(s);
}

// ===========================================================================
// Playback helpers
// ===========================================================================
function playAudio(filePath) {
    if (window.pywebview) window.pywebview.api.play_audio(filePath);
}
function showInFolder(filePath) {
    if (window.pywebview) window.pywebview.api.show_in_folder(filePath);
}

function redownload(btn, url, format) {
    if (!window.pywebview) return;
    const original = btn.innerHTML;
    btn.innerHTML = icon('circle-notch spin');
    btn.disabled = true;
    window.pywebview.api.download_audio(url.trim(), format, downloadOptions).then(r => {
        btn.innerHTML = original;
        btn.disabled = false;
        if (!r.success) { toast('Re-download failed: ' + r.error, 'error'); }
        else { toast('Re-download started', 'success'); }
    }).catch(() => {
        btn.innerHTML = original;
        btn.disabled = false;
        toast('Re-download error', 'error');
    });
}

// ===========================================================================
// Toasts
// ===========================================================================
function toast(message, type = 'info') {
    const icons = { success: 'check-circle', error: 'exclamation-circle', info: 'info-circle' };
    document.querySelectorAll('.toast').forEach(t => t.remove());
    const el = document.createElement('div');
    el.className = `toast toast-${type}`;
    el.innerHTML = icon(icons[type] || 'info-circle');
    const span = document.createElement('span');
    span.textContent = message;
    el.appendChild(span);
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 3000);
}

// ===========================================================================
// Search overlay
// ===========================================================================
function toggleSearch() {
    const overlay = document.getElementById('search-overlay');
    const input = document.getElementById('search-input');
    if (!overlay) return;
    const visible = overlay.classList.toggle('visible');
    if (visible && input) input.focus();
}

document.addEventListener('DOMContentLoaded', () => {
    const titlebarSearch = document.getElementById('titlebar-search-btn');
    if (titlebarSearch) titlebarSearch.addEventListener('click', () => toggleSearch());
});

document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        const overlay = document.getElementById('search-overlay');
        if (overlay && overlay.classList.contains('visible')) {
            e.preventDefault();
            overlay.classList.remove('visible');
        }
    }
    if ((e.metaKey || e.ctrlKey) && e.key === 'f') {
        e.preventDefault();
        toggleSearch();
    }
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('[role="button"]')) {
        e.preventDefault();
        e.target.click();
    }
});

// ===========================================================================
// Expose for Python → JS calls
// ===========================================================================
window.updateProgress = updateProgress;
window.updatePlaylistProgress = updatePlaylistProgress;
window.showError = (msg) => { toast(msg, 'error'); resetDownloadButton(); resetPlaylistDownloadButton(); };
window.showSuccess = (msg) => toast(msg, 'success');
window.onDownloadComplete = onDownloadComplete;
window.onDownloadFailed = onDownloadFailed;
window.playAudio = playAudio;
window.showInFolder = showInFolder;
window.addToHistory = addToHistory;
window.updateDownloadStats = updateDownloadStats;
window.startDownload = startDownload;
window.fetchVideoInfo = fetchVideoInfo;
window.fetchPlaylistInfo = fetchPlaylistInfo;