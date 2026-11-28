/*
 * Safe AI User Management
 * Matches the existing FastAPI endpoints in main.py:
 * GET  /api/me
 * GET  /api/get_users_for_admin
 * POST /api/add_user             { username, role }
 * POST /api/change_user_role     { username, role }
 * POST /api/delete_user          { username } (deactivates; does NOT delete rows)
 * POST /api/logout
 * POST /api/activate_user        { username } (requires the included backend patch)
 *
 * Roles are the backend values: user, manager, admin.
 * Uses the existing HttpOnly session cookie; never stores session credentials.
 */
(() => {
  'use strict';

  // Hide the page until administrator access is verified.
  document.documentElement.style.visibility = 'hidden';

  const $ = (id) => document.getElementById(id);
  const ENDPOINTS = Object.freeze({
    me: '/api/me',
    list: '/api/get_users_for_admin',
    add: '/api/add_user',
    role: '/api/change_user_role',
    deactivate: '/api/delete_user',
    activate: '/api/activate_user',
    resetPassword: '/api/admin/reset_password',
    logout: '/api/logout',
    password: '/api/change_password'
  });
  const ROLE_LABELS = Object.freeze({ user: 'User', manager: 'Manager', admin: 'Administrator' });

  let users = [];
  let currentAdmin = null;
  let pending = false;
  let authorized = false;
  let loading = true;
  let toastTimer = null;

  function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[ch]));
  }

  function initials(username) {
    return (String(username).trim().match(/[A-Za-z0-9]/g) || []).slice(0, 2).join('').toUpperCase() || 'SA';
  }

  function toast(message, isError = false) {
    const el = $('toast');
    el.textContent = message;
    el.classList.toggle('error', isError);
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, isError ? 6000 : 3500);
  }

  function setBanner(message = '', isError = false) {
    const el = $('usersFeedback');
    el.textContent = message;
    el.classList.toggle('error', isError);
    el.hidden = !message;
  }

  function clearDisplaySession() {
    // The token itself lives only in the HttpOnly cookie. This clears display metadata.
    try { localStorage.removeItem('safeAiSession'); } catch (_) { /* ignored */ }
    try { sessionStorage.removeItem('safeAiSession'); } catch (_) { /* ignored */ }
  }

  function redirectToLogin() {
    clearDisplaySession();
    window.location.replace('login.html');
  }

  function makeError(response, data) {
    let message = `Request failed (HTTP ${response.status}).`;
    if (typeof data?.detail === 'string') message = data.detail;
    else if (Array.isArray(data?.detail)) message = data.detail.map((x) => x.msg || 'Invalid input').join('; ');
    else if (typeof data?.response === 'string' && response.status >= 400) message = data.response;
    else if (response.status === 404) message = 'The backend endpoint was not found.';
    const error = new Error(message);
    error.status = response.status;
    return error;
  }


  async function api(url, options = {}) {
      // Determine whether this request modifies data
      const method = (options.method || 'GET').toUpperCase();

      // Use CSRF protection for state-changing requests
      const request = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)
          ? csrfFetch
          : fetch;

      let response;
      try {
        response = await request(url, {
        method: options.method || 'GET',
        credentials: 'same-origin',
        cache: 'no-store',
        headers: {
          Accept: 'application/json',
          ...(options.body === undefined ? {} : { 'Content-Type': 'application/json' })
        },
        ...(options.body === undefined ? {} : { body: JSON.stringify(options.body) })
      });
    } catch (_) {
      throw new Error('Cannot connect to the backend. Check that the FastAPI server is running.');
    }

    if (response.status === 401) {
      redirectToLogin();
      const error = new Error('Your session expired. Sign in again.');
      error.status = 401;
      throw error;
    }

    const contentType = response.headers.get('content-type') || '';
    const data = contentType.includes('application/json')
      ? await response.json().catch(() => null)
      : null;

    if (!response.ok) throw makeError(response, data);
    if (data === null) throw new Error('Expected a JSON response from the backend.');
    if (data && !Array.isArray(data) && data.status === 'error') {
      throw new Error(data.response || 'The operation did not succeed.');
    }
    return data;
  }

  function normalizeUser(row) {
    if (!row || typeof row.username !== 'string' || !ROLE_LABELS[row.role]) {
      throw new Error('The server returned an unexpected user record.');
    }
    return {
      id: row.user_id,
      username: row.username,
      role: row.role,
      active: row.is_active === 1 || row.is_active === true || row.is_active === '1'
    };
  }

  function setBusy(value) {
    pending = value;
    $('addUserBtn').disabled = value || !authorized;
    $('refreshUsersBtn').disabled = value || !authorized;
    render();
  }

  function render() {
    const query = $('userSearch').value.trim().toLowerCase();
    const role = $('roleFilter').value;
    const status = $('statusFilter').value;
    const filtered = users.filter((u) =>
      (!query || u.username.toLowerCase().includes(query) || String(u.id).includes(query)) &&
      (role === 'all' || role === u.role) &&
      (status === 'all' || (status === 'active' ? u.active : !u.active))
    );

    $('usersTableBody').innerHTML = filtered.map((u) => {
      const self = u.username === currentAdmin?.username;
      const disabled = pending || !authorized || !u.active || self;
      const roleChoices = Object.entries(ROLE_LABELS).map(([key, label]) =>
        `<option value="${key}" ${key === u.role ? 'selected' : ''}>${label}</option>`
      ).join('');
      const resetDisabled = pending || !authorized || !u.active || self;
      return `<tr>
        <td><div class="user-identity"><span class="user-avatar">${escapeHTML(initials(u.username))}</span>
          <span><strong>${escapeHTML(u.username)}${self ? ' <span class="self-label">(you)</span>' : ''}</strong>
          <small>Application account</small></span></div></td>
        <td><label class="sr-only" for="role-${escapeHTML(u.id)}">Role for ${escapeHTML(u.username)}</label>
          <select class="role-select" id="role-${escapeHTML(u.id)}" data-role-id="${escapeHTML(u.id)}" ${disabled ? 'disabled' : ''}>${roleChoices}</select></td>
        <td><span class="status-pill ${u.active ? 'active' : 'inactive'}">${u.active ? 'Active' : 'Inactive'}</span></td>
        <td>${escapeHTML(u.id)}</td>
        <td><div class="row-actions">
          <button class="row-action reset" type="button" data-reset-id="${escapeHTML(u.id)}" ${resetDisabled}>Reset password</button>
          <button class="row-action ${u.active ? 'danger' : ''}" type="button"
            data-toggle-id="${escapeHTML(u.id)}" ${pending || !authorized || self ? 'disabled' : ''}>
            ${u.active ? 'Deactivate' : 'Reactivate'}</button>
        </div></td>
      </tr>`;
    }).join('');

    const noResults = filtered.length === 0;
    $('emptyUsers').hidden = !noResults;
    $('emptyUsers').textContent = loading ? 'Loading accounts…'
      : !authorized ? 'Administrator access is required.'
      : users.length === 0 ? 'No accounts found.'
      : 'No users match these filters.';
    $('resultsCount').textContent = loading ? 'Loading accounts…' : `Showing ${filtered.length} of ${users.length} accounts`;
    $('totalUsers').textContent = String(users.length);
    $('activeUsers').textContent = String(users.filter((u) => u.active).length);
    $('adminUsers').textContent = String(users.filter((u) => u.role === 'admin').length);
  }

  async function loadUsers() {
    loading = true;
    render();
    try {
      const data = await api(ENDPOINTS.list);
      // Existing FastAPI route returns an array, not { users: [...] }.
      if (!Array.isArray(data)) throw new Error('Expected an array of users from /api/get_users_for_admin.');
      users = data.map(normalizeUser);
      setBanner();
    } catch (error) {
      users = [];
      // Access may have been revoked since the page was opened.
      if (error.status === 403) {
        authorized = false;
        $('addUserBtn').disabled = true;
        $('refreshUsersBtn').disabled = true;

        document.documentElement.style.visibility = 'hidden';
        window.location.replace('index.html');
        return;
      }
      if (error.status !== 401) setBanner(error.message, true);
    } finally {
      loading = false;
      render();
    }
  }

  async function perform(action) {
    if (pending || !authorized) return;
    setBusy(true);
    try {
      const result = await action();
      await loadUsers();
      return result;
    } catch (error) {
      if (error.status !== 401) toast(error.message, true);
      return null;
    } finally {
      setBusy(false);
    }
  }

  function updateAccountHeader() {
    const username = currentAdmin?.username || 'Administrator';
    $('sidebarName').textContent = username;
    $('topName').textContent = username;
    $('sidebarAvatar').textContent = initials(username);
    $('topAvatar').textContent = initials(username);
    $('sidebarRole').textContent = 'Admin · Sandbox';
    $('topRole').textContent = 'Admin · Sandbox';
    $('usersMenuName').textContent = username;
    $('usersMenuRole').textContent = 'Administrator account';
  }

  // Search and filters affect the table, not the backend.
  ['userSearch', 'roleFilter', 'statusFilter'].forEach((id) => {
    $(id).addEventListener(id === 'userSearch' ? 'input' : 'change', render);
  });

  $('usersTableBody').addEventListener('change', async (event) => {
    const id = event.target.dataset.roleId;
    if (!id) return;
    const user = users.find((x) => String(x.id) === id);
    const nextRole = event.target.value;
    if (!user || !user.active || user.username === currentAdmin?.username || !ROLE_LABELS[nextRole]) {
      render();
      return;
    }
    if (nextRole === user.role) return;
    if (user.role === 'admin' && nextRole !== 'admin' &&
      !window.confirm(`Remove administrator permissions from ${user.username}?`)) {
      render();
      return;
    }
    const result = await perform(() => api(ENDPOINTS.role, {
      method: 'POST', body: { username: user.username, role: nextRole }
    }));
    if (result) toast(`${user.username}'s role is now ${ROLE_LABELS[nextRole]}.`);
  });

  $('usersTableBody').addEventListener('click', async (event) => {
    const resetButton = event.target.closest('[data-reset-id]');
    if (resetButton && !pending) {
      const user = users.find((x) => String(x.id) === resetButton.dataset.resetId);
      if (!user || !user.active || user.username === currentAdmin?.username) return;
      if (!window.confirm(`Force a password reset for ${user.username}? Their current sessions will be signed out.`)) return;
      const result = await perform(() => api(ENDPOINTS.resetPassword, {
        method: 'POST', body: { username: user.username }
      }));
      if (result?.temporary_password) {
        $('passwordDialogTitle').textContent = 'Temporary password generated';
        $('passwordDialogMessage').textContent = `A temporary password was generated for ${user.username}. They must choose a new password the next time they sign in. Save and share this password securely; it will not be shown again after closing this window.`;
        $('createdUsername').textContent = user.username;
        $('temporaryPassword').value = result.temporary_password;
        passwordDialog.showModal();
        toast(`${user.username}'s existing sessions were revoked.`);
      }
      return;
    }

    const button = event.target.closest('[data-toggle-id]');
    if (!button || pending) return;
    const user = users.find((x) => String(x.id) === button.dataset.toggleId);
    if (!user || user.username === currentAdmin?.username) return;
    const verb = user.active ? 'deactivate' : 'reactivate';
    if (!window.confirm(`Are you sure you want to ${verb} ${user.username}?`)) return;
    const result = await perform(() => api(user.active ? ENDPOINTS.deactivate : ENDPOINTS.activate, {
      method: 'POST', body: { username: user.username }
    }));
    if (result) toast(`${user.username} ${user.active ? 'deactivated' : 'reactivated'}.`);
  });

  $('refreshUsersBtn').addEventListener('click', () => {
    if (!pending && authorized) loadUsers();
  });

  const addDialog = $('userDialog');
  const closeAddDialog = () => { if (addDialog.open) addDialog.close(); };
  $('addUserBtn').addEventListener('click', () => {
    if (pending || !authorized) return;
    $('addUserForm').reset();
    addDialog.showModal();
    $('newUsername').focus();
  });
  $('closeDialogBtn').addEventListener('click', closeAddDialog);
  $('cancelAddBtn').addEventListener('click', closeAddDialog);
  addDialog.addEventListener('click', (event) => { if (event.target === addDialog) closeAddDialog(); });

  const passwordDialog = $('passwordDialog');
  function closePasswordDialog() { if (passwordDialog.open) passwordDialog.close(); }
  passwordDialog.addEventListener('close', () => {
    $('temporaryPassword').value = ''; // Clear one-time credential from the DOM.
  });
  $('closePasswordBtn').addEventListener('click', closePasswordDialog);
  $('copyPasswordBtn').addEventListener('click', async () => {
    const input = $('temporaryPassword');
    try {
      await navigator.clipboard.writeText(input.value);
      toast('Temporary password copied.');
    } catch (_) {
      input.focus();
      input.select();
      toast('Select and copy the temporary password.', true);
    }
  });

  $('addUserForm').addEventListener('submit', async (event) => {
    event.preventDefault();
    const username = $('newUsername').value.trim();
    const role = $('newUserRole').value;
    if (!username || !ROLE_LABELS[role] || pending) return;
    if (users.some((u) => u.username.toLowerCase() === username.toLowerCase())) {
      toast('That username is already in use.', true);
      return;
    }

    const submitButton = $('addUserForm').querySelector('button[type="submit"]');
    submitButton.disabled = true;
    try {
      const result = await perform(() => api(ENDPOINTS.add, {
        method: 'POST', body: { username, role }
      }));
      if (!result) return;
      closeAddDialog();
      $('userSearch').value = '';
      $('roleFilter').value = 'all';
      $('statusFilter').value = 'all';
      render();

      // Current backend returns the password inside the response sentence.
      // Also accept {temporary_password: "..."} if the backend is improved later.
      const temporaryPassword = result.temporary_password ||
        (typeof result.response === 'string'
          ? (result.response.match(/First-time password is\s+(.+)$/s)?.[1] || '')
          : '');
      if (temporaryPassword) {
        $('passwordDialogTitle').textContent = 'Save the temporary password';
        $('passwordDialogMessage').textContent = `The account ${username} was created. Share this password securely. The user must replace it at first sign-in, and it will not appear here again after you close this window.`;
        $('createdUsername').textContent = username;
        $('temporaryPassword').value = temporaryPassword;
        passwordDialog.showModal();
      } else {
        toast(`Created ${username}, but the backend did not return a temporary password.`, true);
      }
    } finally {
      submitButton.disabled = false;
    }
  });

  // Same theme key and shell class as the Dashboard and System Logs page.
  const shell = $('dashboardShell');
  const themeButton = $('themeToggle');
  const themeKey = 'safeAiDashboardTheme';
  let savedTheme = 'light';
  try { savedTheme = localStorage.getItem(themeKey) || 'light'; } catch (_) { /* ignored */ }
  shell.classList.toggle('dark', savedTheme === 'dark');
  function updateThemeLabel() {
    const dark = shell.classList.contains('dark');
    themeButton.innerHTML = dark ? '☀ <span>Light mode</span>' : '☾ <span>Dark mode</span>';
    themeButton.setAttribute('aria-pressed', String(dark));
  }
  updateThemeLabel();
  themeButton.addEventListener('click', () => {
    shell.classList.toggle('dark');
    try { localStorage.setItem(themeKey, shell.classList.contains('dark') ? 'dark' : 'light'); } catch (_) { /* ignored */ }
    updateThemeLabel();
  });

  // Same top-right account actions as System Logs.
  const accountButton = $('accountChip');
  const accountMenu = $('usersAccountMenu');
  function closeAccountMenu() {
    accountMenu.hidden = true;
    accountButton.setAttribute('aria-expanded', 'false');
  }
  accountButton.addEventListener('click', () => {
    const nextOpen = accountMenu.hidden;
    accountMenu.hidden = !nextOpen;
    accountButton.setAttribute('aria-expanded', String(nextOpen));
  });
  document.addEventListener('click', (event) => {
    if (!event.target.closest('.users-account-wrap')) closeAccountMenu();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeAccountMenu();
  });

  const changePasswordDialog = $('changePasswordDialog');
  const changePasswordForm = $('changePasswordForm');
  const changePasswordError = $('changePasswordError');
  const savePasswordButton = $('savePasswordBtn');
  function closeChangePassword() {
    if (changePasswordDialog.open) changePasswordDialog.close();
  }
  $('changePasswordBtn').addEventListener('click', () => {
    closeAccountMenu();
    changePasswordError.hidden = true;
    changePasswordError.textContent = '';
    changePasswordDialog.showModal();
    $('currentPassword').focus();
  });
  $('cancelPasswordBtn').addEventListener('click', closeChangePassword);
  $('cancelPasswordX').addEventListener('click', closeChangePassword);
  changePasswordDialog.addEventListener('close', () => {
    changePasswordForm.reset();
    changePasswordError.textContent = '';
    changePasswordError.hidden = true;
  });
  changePasswordForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (savePasswordButton.disabled) return;
    const oldPassword = $('currentPassword').value;
    const newPassword = $('newPassword').value;
    const confirmPassword = $('confirmPassword').value;
    changePasswordError.hidden = true;
    if (newPassword.length < 12 || newPassword !== confirmPassword) {
      changePasswordError.textContent = newPassword.length < 12
        ? 'The new password must contain at least 12 characters.'
        : 'The new passwords do not match.';
      changePasswordError.hidden = false;
      return;
    }
    savePasswordButton.disabled = true;
    try {
      await api(ENDPOINTS.password, {
        method: 'POST',
        body: {
          old_password: oldPassword,
          new_password: newPassword,
          confirm_password: confirmPassword
        }
      });
      // Sign out after changing the password even on backends that don't revoke sessions.
      try { await api(ENDPOINTS.logout, { method: 'POST' }); } catch (_) { /* Already revoked or unavailable. */ }
      redirectToLogin();
    } catch (error) {
      if (error.status === 401) return;
      changePasswordError.textContent = error.message || 'Unable to change password.';
      changePasswordError.hidden = false;
    } finally {
      savePasswordButton.disabled = false;
    }
  });

  const signOutButton = $('signOutBtn');
  signOutButton.addEventListener('click', async () => {
    if (signOutButton.disabled) return;
    signOutButton.disabled = true;
    try {
      await api(ENDPOINTS.logout, { method: 'POST' });
      redirectToLogin();
    } catch (error) {
      if (error.status !== 401) toast(`Unable to sign out: ${error.message}`, true);
      signOutButton.disabled = false;
    }
  });

    async function initialize() {
      render();
      $('addUserBtn').disabled = true;
      $('refreshUsersBtn').disabled = true;

      try {
        // Verify the authenticated session with the backend.
        const me = await api(ENDPOINTS.me);

        // Restrict this page to administrators.
        if (me.role !== 'admin') {
          window.location.replace('index.html');
          return;
        }

        // Require mandatory password changes before granting access.
        if (me.must_change_password) {
          window.location.replace('login.html');
          return;
        }

        currentAdmin = {
          username: String(me.username),
          role: me.role
        };

        authorized = true;
        updateAccountHeader();

        $('addUserBtn').disabled = false;
        $('refreshUsersBtn').disabled = false;

        // Administrator access has been verified.
        document.documentElement.style.visibility = 'visible';

        await loadUsers();

      } catch (error) {
        console.error('Session validation failed:', error);
        redirectToLogin();
      }
    }
  initialize();
})();
