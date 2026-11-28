(() => {
  'use strict';
  const shell = document.getElementById('dashboardShell');
  const themeButton = document.getElementById('themeToggle');
  const toast = document.getElementById('toast');
  const usersList = document.getElementById('activeUsersList');
  let toastTimer;

  function showToast(message, isError = false) {
    toast.textContent = message;
    toast.classList.toggle('error', isError);
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 3500);
  }
  function initials(value) {
    return String(value || 'SA').split(/[\s._-]+/).filter(Boolean).slice(0,2).map(part => part[0]).join('').toUpperCase();
  }
  function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  }

  async function initializeDashboard() {
    let response;
    try {
      response = await fetch('/api/me', { credentials: 'same-origin', cache: 'no-store' });
    } catch (_) {
      window.location.replace('login.html');
      return;
    }
    if (!response.ok) {
      window.location.replace('login.html');
      return;
    }
    const account = await response.json();
    const role = String(account.role || '').toLowerCase();
    if (!['manager', 'admin'].includes(role)) {
      window.location.replace('index.html');
      return;
    }

    const displayName = account.username || 'Account';
    document.getElementById('sidebarName').textContent = displayName;
    document.getElementById('topName').textContent = displayName;
    document.getElementById('sidebarRole').textContent = role === 'admin' ? 'Admin · Sandbox' : 'Manager · Sandbox';
    document.getElementById('topRole').textContent = role === 'admin' ? 'Admin · Sandbox' : 'Manager · Sandbox';
    document.querySelectorAll('[data-admin-only]').forEach(link => { link.hidden = role !== 'admin'; });

    const savedTheme = localStorage.getItem('safeAiDashboardTheme');
    if (savedTheme === 'dark') shell.classList.add('dark');
    function renderThemeButton() {
      const dark = shell.classList.contains('dark');
      themeButton.innerHTML = dark ? '☀ <span>Light mode</span>' : '☾ <span>Dark mode</span>';
      themeButton.setAttribute('aria-pressed', String(dark));
    }
    renderThemeButton();
    themeButton.addEventListener('click', () => {
      shell.classList.toggle('dark');
      localStorage.setItem('safeAiDashboardTheme', shell.classList.contains('dark') ? 'dark' : 'light');
      renderThemeButton();
    });
    document.getElementById('accountChip').addEventListener('click', () => showToast('Signed in as ' + displayName + ' · ' + role + ' · Sandbox.'));
    document.getElementById('signOutBtn').addEventListener('click', async () => {
      try {
        const response = await csrfFetch('/api/logout', { method: 'POST', credentials: 'same-origin' });
        if (!response.ok) throw new Error('Sign out failed.');
      } catch (error) {
        showToast(error.message || 'Unable to sign out. Please try again.', true);
        return;
      }
      localStorage.removeItem('safeAiSession');
      sessionStorage.removeItem('safeAiSession');
      window.location.href = 'login.html';
    });
    // Load dashboard metrics and active users concurrently.
    await Promise.all([
      loadDashboardMetrics(),
      loadActiveUsers()
    ]);

    // Refresh both metrics and active users.
    document.getElementById('refreshUsersBtn').addEventListener('click', async () => {
      await Promise.all([
        loadDashboardMetrics(),
        loadActiveUsers()
      ]);
    });
  }

    // Retrieve aggregated AI request metrics from the backend.
    async function loadDashboardMetrics() {
      const fields = [
        'totalRequests',
        'approvedRequests',
        'blockedRequests',
        'approvalRate',
        'blockedRate',
        'approvedOutcome',
        'blockedOutcome',
        'otherOutcome'
      ];

      try {
        const response = await fetch('/api/manager/metrics', {
          credentials: 'same-origin',
          cache: 'no-store'
        });

        if (!response.ok) {
          throw new Error('Unable to load dashboard metrics.');
        }

        const metrics = await response.json();

        // Update the dashboard metric cards.
        document.getElementById('totalRequests').textContent =
          metrics.total_requests.toLocaleString();

        document.getElementById('approvedRequests').textContent =
          metrics.approved_requests.toLocaleString();

        document.getElementById('blockedRequests').textContent =
          metrics.blocked_requests.toLocaleString();

        // Display request outcome percentages.
        document.getElementById('approvalRate').textContent =
          metrics.approval_rate.toFixed(1) + '%';

        document.getElementById('blockedRate').textContent =
          metrics.blocked_rate.toFixed(1) + '%';

        // Update the request outcome summary.
        document.getElementById('approvedOutcome').textContent =
          metrics.approved_requests.toLocaleString();

        document.getElementById('blockedOutcome').textContent =
          metrics.blocked_requests.toLocaleString();

        document.getElementById('otherOutcome').textContent =
          metrics.other_requests.toLocaleString();

      } catch (error) {
        // Clear unavailable metrics instead of displaying misleading data.
        fields.forEach(id => {
          document.getElementById(id).textContent = '—';
        });

        showToast('Unable to load dashboard metrics.', true);
        console.error('Dashboard metrics error:', error);
      }
    }

  async function loadActiveUsers() {
    usersList.innerHTML = '<li class="active-users-empty">Loading active users…</li>';
    try {
      const response = await fetch('/api/get_users_for_manager', { credentials: 'same-origin', cache: 'no-store' });
      if (!response.ok) throw new Error(response.status === 403 ? 'Manager access is required.' : 'Unable to load active users.');
      const users = await response.json();
      const visibleUsers = Array.isArray(users) ? users.filter(user => user.role !== 'admin') : [];
      document.getElementById('activeUsersCount').textContent = String(visibleUsers.length);
      if (!visibleUsers.length) {
        usersList.innerHTML = '<li class="active-users-empty">There are no active users to display.</li>';
        return;
      }
      usersList.innerHTML = visibleUsers.map(user => {
        const username = escapeHTML(user.username);
        const role = String(user.role || 'user').toLowerCase();
        const roleLabel = role === 'manager' ? 'Manager' : 'User';
        return '<li class="active-user-item"><span class="active-user-avatar">' + escapeHTML(initials(user.username)) + '</span><span class="active-user-meta"><strong>' + username + '</strong><small>' + roleLabel + '</small></span><span class="active-user-state">Active</span></li>';
      }).join('');
    } catch (error) {
      document.getElementById('activeUsersCount').textContent = '—';
      usersList.innerHTML = '<li class="active-users-empty">' + escapeHTML(error.message) + '</li>';
    }
  }

  initializeDashboard();
})();
