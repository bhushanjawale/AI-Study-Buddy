/* ── API Configuration ─────────────────────────────────────────────────────── */
// Use the current origin when Flask serves the frontend.  Keep the localhost
// fallback for opening the HTML with a separate development web server.
const API_BASE = (window.location.port === '5000' || !window.location.port)
  ? `${window.location.origin}/api`
  : 'http://localhost:5000/api';

/* ── Auth Helpers ──────────────────────────────────────────────────────────── */
const Auth = {
  getToken: () => localStorage.getItem('studybuddy_token'),
  getUser: () => JSON.parse(localStorage.getItem('studybuddy_user') || 'null'),
  setSession: (token, user) => {
    localStorage.setItem('studybuddy_token', token);
    localStorage.setItem('studybuddy_user', JSON.stringify(user));
  },
  clearSession: () => {
    localStorage.removeItem('studybuddy_token');
    localStorage.removeItem('studybuddy_user');
  },
  requireAuth: () => {
    if (!Auth.getToken()) {
      window.location.href = '/pages/login.html';
      return false;
    }
    return true;
  },

  // Silently verify token with backend on page load.
  // If backend verify fails for ANY reason, trust the local token.
  // Only redirect to login if there is NO token at all.
  verifyWithBackend: async () => {
    const token = Auth.getToken();
    if (!token) {
      window.location.href = '/pages/login.html';
      return false;
    }
    // Token exists — trust it and render the page
    // Backend verify runs in background only to refresh user profile data
    fetch(`${API_BASE}/auth/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ idToken: token }),
    }).then(r => r.json()).then(data => {
      if (data.success && data.name) {
        const existing = Auth.getUser() || {};
        Auth.setSession(token, { ...existing, uid: data.uid, name: data.name, email: data.email });
      }
    }).catch(() => {});
    return true;
  },

  // Refresh Firebase ID token using the Firebase JS SDK (loaded on auth pages)
  // On dashboard pages, we use the stored token directly — Firebase tokens last 1 hour
  // This helper refreshes it if a firebase auth instance is available on the page
  refreshToken: async () => {
    try {
      if (window._firebaseAuth && window._firebaseAuth.currentUser) {
        const newToken = await window._firebaseAuth.currentUser.getIdToken(true);
        const user = Auth.getUser();
        Auth.setSession(newToken, user);
        return newToken;
      }
    } catch (e) {
      // ignore — use existing token
    }
    return Auth.getToken();
  }
};

/* ── API Client ────────────────────────────────────────────────────────────── */
const API = {
  async request(method, endpoint, body = null, isFormData = false, retried = false) {
    const token = Auth.getToken();
    const headers = {};
    if (token) headers['Authorization'] = `Bearer ${token}`;
    if (!isFormData) headers['Content-Type'] = 'application/json';

    const opts = { method, headers };
    if (body) opts.body = isFormData ? body : JSON.stringify(body);

    try {
      const res = await fetch(`${API_BASE}${endpoint}`, opts);
      const data = await res.json();

      // On 401, try refreshing the token once before giving up
      if (res.status === 401 && !retried) {
        const newToken = await Auth.refreshToken();
        if (newToken && newToken !== token) {
          return API.request(method, endpoint, body, isFormData, true);
        }
        // Only redirect to login for auth-specific endpoints
        if (endpoint.startsWith('/auth')) {
          Auth.clearSession();
          window.location.href = '/pages/login.html';
          return null;
        }
        // For other endpoints, just return the error
        return data;
      }

      return data;
    } catch (err) {
      console.error('API error:', err);
      return { success: false, error: 'Network error. Please check your connection.' };
    }
  },
  get: (ep) => API.request('GET', ep),
  post: (ep, body) => API.request('POST', ep, body),
  delete: (ep) => API.request('DELETE', ep),
  upload: (ep, formData) => API.request('POST', ep, formData, true),
};

/* ── Sidebar Builder ───────────────────────────────────────────────────────── */
function buildSidebar(activePage) {
  const user = Auth.getUser() || {};
  const initials = (user.name || 'U').split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);

  const navItems = [
    { href: '/pages/dashboard.html', icon: '&#127968;', label: 'Dashboard',  id: 'dashboard' },
    { href: '/pages/tutor.html',     icon: '&#129302;', label: 'AI Tutor',   id: 'tutor' },
    { href: '/pages/notes.html',     icon: '&#128218;', label: 'My Notes',   id: 'notes' },
    { href: '/pages/quiz.html',      icon: '&#9999;',   label: 'Quiz',       id: 'quiz' },
    { href: '/pages/flashcards.html',icon: '&#127183;', label: 'Flashcards', id: 'flashcards' },
    { href: '/pages/progress.html',  icon: '&#128202;', label: 'Progress',   id: 'progress' },
    { href: '/pages/settings.html',  icon: '&#9881;',   label: 'Settings',   id: 'settings' },
  ];

  const navHTML = navItems.map(item => `
    <a href="${item.href}" class="nav-item ${activePage === item.id ? 'active' : ''}">
      <span class="nav-icon">${item.icon}</span>
      ${item.label}
    </a>
  `).join('');

  return `
    <aside class="sidebar" id="sidebar">
      <div class="sidebar-logo">
        <div class="logo-icon">&#127891;</div>
        <div>
          <span>Study Buddy</span>
          <small>AI-Powered Learning</small>
        </div>
      </div>
      <nav class="sidebar-nav">
        <div class="nav-section">Menu</div>
        ${navHTML}
      </nav>
      <div class="sidebar-footer">
        <div class="user-info" onclick="handleLogout()">
          <div class="user-avatar">${initials}</div>
          <div class="user-details">
            <div class="user-name">${user.name || 'Student'}</div>
            <div class="user-email">${user.email || ''}</div>
          </div>
          <span style="color:var(--text-3);font-size:.8rem">&#8617;</span>
        </div>
      </div>
    </aside>
  `;
}

async function handleLogout() {
  await API.post('/auth/logout', {});
  Auth.clearSession();
  window.location.href = '/pages/login.html';
}

/* ── Toast Notifications ───────────────────────────────────────────────────── */
function showToast(message, type = 'info', duration = 3500) {
  const colors = { success: '#10b981', error: '#ef4444', info: '#6366f1', warning: '#f59e0b' };
  const toast = document.createElement('div');
  toast.style.cssText = `
    position:fixed;bottom:1.5rem;right:1.5rem;z-index:9999;
    background:${colors[type] || colors.info};color:white;
    padding:.75rem 1.25rem;border-radius:8px;font-size:.875rem;font-weight:500;
    box-shadow:0 4px 12px rgba(0,0,0,.15);max-width:320px;
    animation:sbSlideIn .3s ease;
  `;
  toast.textContent = message;
  if (!document.getElementById('sb-toast-style')) {
    const s = document.createElement('style');
    s.id = 'sb-toast-style';
    s.textContent = `@keyframes sbSlideIn{from{transform:translateX(110%);opacity:0}to{transform:translateX(0);opacity:1}}`;
    document.head.appendChild(s);
  }
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), duration);
}

/* ── Source Citations Renderer ─────────────────────────────────────────────── */
function renderSources(sources) {
  if (!sources || sources.length === 0) return '';
  const items = sources.map(s =>
    `<div class="source-item">
      <span class="source-icon">&#128196;</span>
      <span>${s.filename}${s.page ? ` &mdash; Page ${s.page}` : ''}
      ${s.score ? `<span class="text-xs text-muted">(${(s.score * 100).toFixed(0)}% match)</span>` : ''}
      </span>
    </div>`
  ).join('');
  return `<div class="sources-list">
    <div class="sources-title">&#128206; Sources</div>
    ${items}
  </div>`;
}

/* ── Markdown-lite renderer ────────────────────────────────────────────────── */
function renderMarkdown(text) {
  if (!text) return '';
  return text
    .replace(/^## (.+)$/gm, '<h3 style="margin:.75rem 0 .4rem;color:var(--text)">$1</h3>')
    .replace(/^### (.+)$/gm, '<h4 style="margin:.5rem 0 .3rem;color:var(--text)">$1</h4>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/^- (.+)$/gm, '<li style="margin:.2rem 0 .2rem 1rem">$1</li>')
    .replace(/^(\d+)\. (.+)$/gm, '<li style="margin:.2rem 0 .2rem 1.5rem;list-style:decimal">$2</li>')
    .replace(/\n\n/g, '</p><p style="margin:.5rem 0">')
    .replace(/\n/g, '<br>');
}

/* ── Mobile sidebar toggle ─────────────────────────────────────────────────── */
function initMobileSidebar() {
  const sidebar = document.getElementById('sidebar');
  if (!sidebar) return;
  const toggle = document.createElement('button');
  toggle.innerHTML = '&#9776;';
  toggle.style.cssText = `
    display:none;position:fixed;top:1rem;left:1rem;z-index:200;
    background:var(--primary);color:white;border:none;
    width:36px;height:36px;border-radius:8px;font-size:1.1rem;cursor:pointer;
  `;
  toggle.onclick = () => sidebar.classList.toggle('open');
  document.body.appendChild(toggle);
  const check = () => { toggle.style.display = window.innerWidth <= 768 ? 'flex' : 'none'; };
  check();
  window.addEventListener('resize', check);
}
