(async () => {
  'use strict';

  // Hide the page until administrator access is verified.
  document.documentElement.style.visibility = 'hidden';

  const $ = id => document.getElementById(id);
  const PAGE_SIZE = 50;
  let currentPage = 1;
  let totalPages = 1;
  let loading = false;

    // Verify the authenticated session and administrator role
    // before initializing the Logs page.
    let currentUser;

    try {
      const response = await fetch('/api/me', {
        credentials: 'same-origin',
        cache: 'no-store'
      });

      if (response.status === 401) {
        clearDisplaySession();
        window.location.replace('login.html');
        return;
      }

      if (!response.ok) {
        throw new Error(`Session validation failed: ${response.status}`);
      }

      currentUser = await response.json();

      // Restrict this page to administrators.
      if (String(currentUser.role || '').toLowerCase() !== 'admin') {
        window.location.replace('index.html');
        return;
      }

      // Prevent access while a mandatory password change is pending.
      if (currentUser.must_change_password) {
        window.location.replace('login.html');
        return;
      }

    } catch (error) {
      console.error('Session validation failed:', error);
      window.location.replace('login.html');
      return;
    }

  // Match the Dashboard theme preference.
  const shell = $('dashboardShell');
  const themeKey = 'safeAiDashboardTheme';
  shell.classList.toggle('dark', localStorage.getItem(themeKey) === 'dark');
  function syncTheme() {
    const dark = shell.classList.contains('dark');
    $('themeToggle').innerHTML = dark ? '☀ <span>Light mode</span>' : '☾ <span>Dark mode</span>';
    $('themeToggle').setAttribute('aria-pressed', String(dark));
  }
  syncTheme();
  $('themeToggle').addEventListener('click', () => {
    shell.classList.toggle('dark');
    localStorage.setItem(themeKey, shell.classList.contains('dark') ? 'dark' : 'light');
    syncTheme();
  });

  function username(entry) {
    return entry.username || (entry.user_id == null ? 'System' : `User #${entry.user_id}`);
  }
  function formatTime(raw) {
    if (!raw) return '—';
    const value = new Date(raw);
    return Number.isNaN(value.getTime()) ? String(raw) : value.toLocaleString();
  }
  function statusClass(raw) {
    const value = String(raw || '').toLowerCase();
    if (['allowed', 'approved', 'success', 'completed', 'ok'].includes(value)) return 'approved';
    if (['blocked', 'denied', 'rejected'].includes(value)) return 'blocked';
    if (['failed', 'error', 'failure'].includes(value)) return 'failed';
    return 'info';
  }
  function putCell(row, value, className = '') {
    const td = row.insertCell();
    if (className) td.className = className;
    td.textContent = value == null ? '' : String(value);
    return td;
  }
  function putSpan(parent, value, className) {
    const span = document.createElement('span');
    span.className = className;
    span.textContent = value == null ? '' : String(value);
    parent.appendChild(span);
    return span;
  }
  function details(entry) {
    return [
      entry.reason,
      entry.user_question && `Question: ${entry.user_question}`,
      entry.generated_sql && `SQL: ${entry.generated_sql}`,
      entry.response_sent && `Response: ${entry.response_sent}`,
      entry.request_id && `Request ID: ${entry.request_id}`
    ].filter(Boolean).join('\n') || '—';
  }
  function render(entries, total) {
    const rows = $('logRows');
    rows.replaceChildren();
    for (const entry of entries) {
      const row = rows.insertRow();
      putCell(row, formatTime(entry.timestamp));
      const userCell = row.insertCell();
      putSpan(userCell, username(entry), 'user-name');
      putSpan(userCell, entry.user_id == null ? 'System' : `ID: ${entry.user_id}`, 'user-role');
      const typeCell = row.insertCell();
      const typeWrapper = putSpan(typeCell, '', 'event-cell');
      putSpan(typeWrapper, '▤', 'event-icon');
      typeWrapper.append(document.createTextNode(String(entry.event_type || 'Unknown').replaceAll('_', ' ')));
      const statusCell = row.insertCell();
      putSpan(statusCell, entry.status || 'Info', `status ${statusClass(entry.status)}`);
      const fullDetails = details(entry);
      const detailCell = row.insertCell();
      putSpan(detailCell, fullDetails, 'details-text');
    }
    const start = total === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
    const end = total === 0 ? 0 : start + entries.length - 1;
    $('shownCount').textContent = total === 0 ? '0' : `${start}–${end}`;
    $('totalCount').textContent = String(total);
    $('emptyState').hidden = entries.length !== 0;
    if (!entries.length) $('emptyState').textContent = 'No audit events match these filters.';
  }
  function updatePagination() {
    $('pageLabel').textContent = `Page ${currentPage} of ${totalPages}`;
    $('prevPage').disabled = loading || currentPage <= 1;
    $('nextPage').disabled = loading || currentPage >= totalPages;
  }
  function setLoading(value) {
    loading = value;
    $('refreshLogs').disabled = value;
    $('applyFilters').disabled = value;
    updatePagination();
  }
  function populateSelect(id, values, allLabel) {
    const select = $(id);
    const oldValue = select.value;
    select.replaceChildren(new Option(allLabel, 'all'));
    [...new Set(values.filter(Boolean))].sort().forEach(value => {
      select.add(new Option(value, value));
    });
    if ([...select.options].some(option => option.value === oldValue)) {
      select.value = oldValue;
    }
  }
  function queryParams(page) {
    const params = new URLSearchParams({page: String(page), limit: String(PAGE_SIZE)});
    if ($('userFilter').value !== 'all') params.set('username', $('userFilter').value);
    if ($('eventFilter').value !== 'all') params.set('event_type', $('eventFilter').value);
    if ($('requestFilter').value.trim()) params.set('request_id', $('requestFilter').value.trim());
    if ($('startDate').value) params.set('start_date', $('startDate').value);
    if ($('endDate').value) params.set('end_date', $('endDate').value);
    return params;
  }

  async function loadLogs(page = 1) {
    if (loading) return;
    if ($('startDate').value && $('endDate').value && $('startDate').value > $('endDate').value) {
      $('loadStatus').textContent = 'Invalid date range';
      $('emptyState').textContent = 'The From date must be on or before the To date.';
      $('emptyState').hidden = false;
      return;
    }
    setLoading(true);
    $('loadStatus').textContent = 'Loading audit records…';
    $('emptyState').hidden = true;
    try {
      const response = await fetch(`/api/logs?${queryParams(page)}`, {
        credentials: 'same-origin', cache: 'no-store'
      });
      if (response.status === 401) {
        localStorage.removeItem('safeAiSession');
        sessionStorage.removeItem('safeAiSession');
        window.location.replace('login.html');
        return;
      }
      // Access may have been revoked since the page was opened.
      if (response.status === 403) {
        document.documentElement.style.visibility = 'hidden';
        $('logRows').replaceChildren();
        window.location.replace('index.html');
        return;
      }
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(typeof errorData.detail === 'string' ? errorData.detail : `Unable to load logs (HTTP ${response.status}).`);
      }
      const data = await response.json();
      // Pagination MUST happen in the database. Don't silently paginate just the latest 100.
      if (!Array.isArray(data.logs) || !Number.isInteger(data.total) || !Number.isInteger(data.pages)) {
        throw new Error('The logs API needs the pagination update (logs, total, pages).');
      }
      currentPage = page;
      totalPages = Math.max(1, data.pages);
      render(data.logs, data.total);
      if (data.filters) {
        populateSelect('userFilter', data.filters.users || [], 'All users');
        populateSelect('eventFilter', data.filters.event_types || [], 'All event types');
      }
      $('loadStatus').textContent = 'Loaded from backend · dates use UTC';
      $('logRows').closest('.table-wrap').scrollTop = 0;
    } catch (error) {
      console.error('Could not load audit records:', error);
      $('logRows').replaceChildren();
      $('shownCount').textContent = '0';
      $('totalCount').textContent = '0';
      $('emptyState').textContent = error.message;
      $('emptyState').hidden = false;
      $('loadStatus').textContent = 'Could not load audit records';
    } finally {
      setLoading(false);
    }
  }

  $('applyFilters').addEventListener('click', () => loadLogs(1));
  $('userFilter').addEventListener('change', () => loadLogs(1));
  $('eventFilter').addEventListener('change', () => loadLogs(1));
  for (const id of ['startDate', 'endDate']) $(id).addEventListener('change', () => loadLogs(1));
  $('requestFilter').addEventListener('keydown', event => {
    if (event.key === 'Enter') { event.preventDefault(); loadLogs(1); }
  });
  $('clearFilters').addEventListener('click', () => {
    $('userFilter').value = 'all';
    $('eventFilter').value = 'all';
    $('requestFilter').value = '';
    $('startDate').value = '';
    $('endDate').value = '';
    loadLogs(1);
  });
  $('refreshLogs').addEventListener('click', () => loadLogs(currentPage));
  $('prevPage').addEventListener('click', () => loadLogs(currentPage - 1));
  $('nextPage').addEventListener('click', () => loadLogs(currentPage + 1));

  // Account controls: identity comes from /api/me, not display-only browser storage.
  const accountButton = $('logsAccountButton');
  const accountMenu = $('logsAccountMenu');
  function hideAccountMenu() {
    accountMenu.hidden = true;
    accountButton.setAttribute('aria-expanded', 'false');
  }
  function showAccountIdentity(user) {
    const name = String(user.username || 'Safe AI User');
    const role = String(user.role || 'user');
    const displayRole = role.charAt(0).toUpperCase() + role.slice(1);
    const avatar = name.split(/\s+/).slice(0, 2)
      .map(word => word[0]).join('').toUpperCase() || 'SA';
    $('sidebarName').textContent = name;
    $('sidebarRole').textContent = `${displayRole} · Sandbox`;
    $('sidebarAvatar').textContent = avatar;
    $('logsAccountName').textContent = name;
    $('logsAccountRole').textContent = `${displayRole} · Sandbox`;
    $('logsAccountAvatar').textContent = avatar;
    $('logsMenuName').textContent = name;
    $('logsMenuRole').textContent = `${displayRole} account`;
  }
  // Display the identity verified during page initialization.
  showAccountIdentity(currentUser);

  accountButton.addEventListener('click', () => {
    const isOpen = accountButton.getAttribute('aria-expanded') === 'true';
    accountMenu.hidden = isOpen;
    accountButton.setAttribute('aria-expanded', String(!isOpen));
  });
  document.addEventListener('click', event => {
    if (!event.target.closest('.logs-account-wrap')) hideAccountMenu();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') hideAccountMenu();
  });

  function clearDisplaySession() {
    sessionStorage.removeItem('safeAiSession');
    localStorage.removeItem('safeAiSession');
  }
  const signOutButton = $('logsSignOutButton');
  signOutButton.addEventListener('click', async () => {
    signOutButton.disabled = true;
    try {
      const response = await csrfFetch('/api/logout', {
        method: 'POST', credentials: 'same-origin'
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      clearDisplaySession();
      window.location.replace('login.html');
    } catch (error) {
      console.error('Logs sign-out failed:', error);
      window.alert('Could not sign out. Please try again.');
      signOutButton.disabled = false;
    }
  });

  const passwordDialog = $('logsPasswordDialog');
  const passwordForm = $('logsPasswordForm');
  const passwordError = $('logsPasswordError');
  const savePasswordButton = $('logsSavePasswordButton');
  $('logsChangePasswordButton').addEventListener('click', () => {
    hideAccountMenu();
    passwordDialog.showModal();
    $('logsCurrentPassword').focus();
  });
  $('logsCancelPasswordButton').addEventListener('click', () => passwordDialog.close());
  passwordDialog.addEventListener('close', () => {
    passwordForm.reset();
    passwordError.textContent = '';
    passwordError.hidden = true;
  });
  passwordForm.addEventListener('submit', async event => {
    event.preventDefault();
    const oldPassword = $('logsCurrentPassword').value;
    const newPassword = $('logsNewPassword').value;
    const confirmPassword = $('logsConfirmPassword').value;
    passwordError.hidden = true;

    if (newPassword.length < 12 || newPassword !== confirmPassword) {
      passwordError.textContent = newPassword.length < 12
        ? 'Your new password must contain at least 12 characters.'
        : 'The new passwords do not match.';
      passwordError.hidden = false;
      return;
    }

    savePasswordButton.disabled = true;
    try {
      const response = await csrfFetch('/api/change_password', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          old_password: oldPassword, new_password: newPassword,
          confirm_password: confirmPassword
        })
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${response.status}`);
      }
      // The backend revokes the sessions after a successful password change.
      passwordForm.reset();
      clearDisplaySession();
      window.location.replace('login.html');
    } catch (error) {
      passwordError.textContent = error.message || 'Password change failed.';
      passwordError.hidden = false;
    } finally {
      savePasswordButton.disabled = false;
    }
  });
  // Administrator access has been verified.
  document.documentElement.style.visibility = 'visible';

  // Retrieve the initial page of audit records.
  loadLogs();
})();

