const storedSession = sessionStorage.getItem('safeAiSession') || localStorage.getItem('safeAiSession');
let signedInSession = null;
try { signedInSession = storedSession ? JSON.parse(storedSession) : null; } catch (_) { signedInSession = null; }
if (!signedInSession || signedInSession.authenticated !== true) {
  window.location.replace('login.html');
  throw new Error('Authentication required: redirecting to Safe AI login.');
}

// Verify the session with the backend when the page loads
document.documentElement.style.visibility = 'hidden';

fetch('/api/me', {
  method: 'GET',
  credentials: 'same-origin',
  cache: 'no-store'
})
.then(response => {
  if (!response.ok) {
    // Remove outdated frontend session information
    sessionStorage.removeItem('safeAiSession');
    localStorage.removeItem('safeAiSession');

    window.location.replace('login.html');
    return null;
  }

  return response.json();
})

.then(user => {
    if (user) {

        // Generate avatar initials from authenticated username.
        const username = user.username || 'Safe AI User';
        const initials = username.trim().split(/\s+/).slice(0, 2)
          .map(part => part.charAt(0).toUpperCase()).join('');
        document.getElementById('accountAvatar').textContent = initials;

        // Managers and administrators can open the Manager Dashboard.
        // Only administrators see User Management and System Logs.
        const role = String(user.role || '').toLowerCase();
        const canViewManagerDashboard = role === 'manager' || role === 'admin';
        const isAdmin = role === 'admin';

        const adminNav = document.getElementById('adminNav');
        adminNav.hidden = !canViewManagerDashboard;
        const dashboardLink = document.getElementById('managerDashboardLink');
        if (dashboardLink) dashboardLink.hidden = !canViewManagerDashboard;
        document.querySelectorAll('[data-admin-only]').forEach(link => {
            link.hidden = !isAdmin;
        });

        // Backend verified the session
        document.documentElement.style.visibility = 'visible';
    }
})
.catch(error => {
  console.error('Session validation failed:', error);
  window.location.replace('login.html');
});


// Light/dark appearance toggle. Preference is saved locally in this browser.
const themeToggle = document.getElementById('themeToggle');
// Start in the screenshot's light layout on first use; preserve the user's choice afterward.
// Versioned key avoids an older prototype's dark preference overriding this updated default.
const THEME_STORAGE_KEY = 'safeAiThemeV2';
const savedTheme = localStorage.getItem(THEME_STORAGE_KEY);
function applyTheme(theme) {
  const isDark = theme === 'dark';
  document.body.classList.toggle('dark-theme', isDark);
  if (themeToggle) {
    themeToggle.setAttribute('aria-pressed', String(isDark));
    themeToggle.title = isDark ? 'Switch to light mode' : 'Switch to dark mode';
    themeToggle.innerHTML = isDark ? '☀ <span>Light mode</span>' : '☾ <span>Dark mode</span>';
  }
}
applyTheme(savedTheme === 'dark' ? 'dark' : 'light');
themeToggle?.addEventListener('click', () => {
  const nextTheme = document.body.classList.contains('dark-theme') ? 'light' : 'dark';
  localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
  applyTheme(nextTheme);
});

const conversation = document.getElementById('conversation');
const form = document.getElementById('chatForm');
const input = document.getElementById('messageInput');
const sendButton = document.getElementById('sendButton');
const newChatBtn = document.getElementById('newChatBtn');
const accountButton = document.getElementById('accountButton');
const accountMenu = document.getElementById('accountMenu');
const chatHistoryList = document.getElementById('chatHistoryList');
const historyError = document.getElementById('historyError');
const welcomeMarkup = conversation.innerHTML;
let activeConversationId = null;
let requestInProgress = false;


// Keep this empty for the UI-only prototype. Once the backend has a route,
// set this to that endpoint and the same payload below can be POSTed to it.
const AGENT_API_URL = '/api/query';
let pendingClarification = null;

// Session/access context is deliberately kept in one place so it can later
// come from the authenticated user/session instead of hard-coded demo data.
const sessionContext = {
  account: signedInSession.account || 'Safe AI User',
  role: signedInSession.role || 'Analyst',
  environment: signedInSession.environment || 'Sandbox',
  database: signedInSession.database || 'Pagila replica',
  productionAccess: signedInSession.productionAccess === true
};

// Reflect the active prototype account in the top-right account menu.
document.querySelectorAll('.account-summary strong').forEach(node => node.textContent = sessionContext.account);
document.querySelectorAll('.account-summary small').forEach(node => node.textContent = `${sessionContext.role} · ${sessionContext.environment}`);
document.querySelectorAll('#accountMenu > strong').forEach(node => node.textContent = sessionContext.account);
document.querySelectorAll('#accountMenu > span:not(.access-badge)').forEach(node => node.textContent = `${sessionContext.role} account`);

// Persist conversations in the authenticated user's SQLite records.
// The backend also uses prior saved messages as trusted conversational context
// when /api/query is called with this conversation_id.
function showHistoryError(message = '') {
  if (!historyError) {
    if (message) console.warn('[Safe AI UI]', message);
    return;
  }

  historyError.textContent = message;
  historyError.hidden = !message;
}


async function historyAPI(path, options = {}) {
    const method = (options.method || 'GET').toUpperCase();

    const request = ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)
        ? csrfFetch
        : fetch;

    const response = await request(path, {
        credentials: 'same-origin',
        ...options,
        headers: {
            'Content-Type': 'application/json',
            ...(options.headers || {})
        }
    });
  if (response.status === 401) {
    sessionStorage.removeItem('safeAiSession');
    localStorage.removeItem('safeAiSession');
    window.location.replace('login.html');
    throw new Error('Session expired.');
  }
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail || `History request failed (${response.status})`);
  return result;
}

function setHistoryBusy(busy) {
  requestInProgress = busy;
  newChatBtn.disabled = busy;

  chatHistoryList?.querySelectorAll('button').forEach(button => {
    button.disabled = busy;
  });
}

function renderChatHistory(chats) {
  if (!chatHistoryList) return;
  chatHistoryList.replaceChildren();
  if (!chats.length) {
    const empty = document.createElement('p');
    empty.className = 'history-empty';
    empty.textContent = 'No saved chats yet.';
    chatHistoryList.appendChild(empty);
    return;
  }
  for (const chat of chats) {
    const entry = document.createElement('div');
    entry.className = 'history-entry';
    const open = document.createElement('button');
    open.type = 'button';
    open.className = 'chat-item' + (chat.conversation_id === activeConversationId ? ' active' : '');
    open.textContent = chat.title;
    open.title = chat.title;
    open.disabled = requestInProgress;
    open.addEventListener('click', () => loadConversation(chat.conversation_id));

    const rename = document.createElement('button');
    rename.type = 'button';
    rename.className = 'history-action';
    rename.title = 'Rename conversation';
    rename.setAttribute('aria-label', `Rename ${chat.title}`);
    rename.textContent = '✎';
    rename.disabled = requestInProgress;
    rename.addEventListener('click', async () => {
      if (requestInProgress) return;
      const title = window.prompt('Rename conversation:', chat.title);
      if (title === null || !title.trim() || title.trim() === chat.title) return;
      try {
        await historyAPI(`/api/conversations/${chat.conversation_id}`, {
          method: 'PATCH', body: JSON.stringify({title: title.trim().slice(0, 100)})
        });
        await refreshChatHistory();
      } catch (error) { showHistoryError(error.message); }
    });

    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'history-action';
    remove.title = 'Delete conversation';
    remove.setAttribute('aria-label', `Delete ${chat.title}`);
    remove.textContent = '×';
    remove.disabled = requestInProgress;
    remove.addEventListener('click', async () => {
      if (requestInProgress || !window.confirm(`Delete "${chat.title}"? This cannot be undone.`)) return;
      try {
        await historyAPI(`/api/conversations/${chat.conversation_id}`, {method: 'DELETE'});
        if (activeConversationId === chat.conversation_id) startNewChat();
        await refreshChatHistory();
      } catch (error) { showHistoryError(error.message); }
    });

    entry.append(open, rename, remove);
    chatHistoryList.appendChild(entry);
  }
}

async function refreshChatHistory() {
  try {
    const data = await historyAPI('/api/conversations?limit=50');
    if (!Array.isArray(data.conversations)) {
      throw new Error('The conversation endpoint returned an invalid response.');
    }
    renderChatHistory(data.conversations);
    showHistoryError();
  } catch (error) {
    console.error('[Safe AI UI] Could not load conversations:', error);
    showHistoryError(error.message || 'Recent chats could not be loaded.');
  }
}

function startNewChat() {
  if (requestInProgress) return;
  activeConversationId = null;
  pendingClarification = null;
  conversation.innerHTML = welcomeMarkup;
  bindSuggestionButtons();
  chatHistoryList?.querySelectorAll('.chat-item.active')
    .forEach(button => button.classList.remove('active'));
  input.focus();
}

async function loadConversation(conversationId) {
  if (requestInProgress) return;
  setHistoryBusy(true);
  try {
    const data = await historyAPI(`/api/conversations/${conversationId}`);
    activeConversationId = conversationId;
    pendingClarification = null;
    conversation.replaceChildren();
    for (const message of data.messages) addMessage(message.role, message.content);
    if (!data.messages.length) {
      conversation.innerHTML = welcomeMarkup;
      bindSuggestionButtons();
    }
    // Reconstruct an unanswered clarification from the last AI message.
    const lastAssistant = [...data.messages].reverse().find(m => m.role === 'assistant');
    if (lastAssistant?.ai_status === 'clarification_needed' &&
        lastAssistant.original_question && lastAssistant.clarification_question) {
      pendingClarification = {
        original_question: lastAssistant.original_question,
        clarification_question: lastAssistant.clarification_question
      };
    }
    showHistoryError();
  } catch (error) {
    console.error('[Safe AI UI] Could not reopen conversation:', error);
    showHistoryError('Could not reopen that chat.');
  } finally {
    setHistoryBusy(false);
    await refreshChatHistory();
  }
}

async function ensureConversation() {
  if (activeConversationId !== null) return activeConversationId;
  const chat = await historyAPI('/api/conversations', {method: 'POST'});
  activeConversationId = chat.conversation_id;
  return activeConversationId;
}

async function saveMessage(role, content, extra = {}) {
  if (activeConversationId === null) return;
  try {
    await historyAPI(`/api/conversations/${activeConversationId}/messages`, {
      method: 'POST', body: JSON.stringify({role, content, ...extra})
    });
    await refreshChatHistory();
  } catch (error) {
    console.error('[Safe AI UI] Message was not saved:', error);
    showHistoryError('History save failed. Your message may not appear after refreshing.');
  }
}

// Load only conversations owned by the authenticated user.
refreshChatHistory();

function addMessage(role, text) {
  let list = document.querySelector('.message-list');
  if (!list) {
    document.getElementById('welcomeState')?.remove();
    list = document.createElement('div');
    list.className = 'message-list';
    conversation.appendChild(list);
  }

  const message = document.createElement('div');
  message.className = `message ${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;
  message.appendChild(bubble);
  list.appendChild(message);
  conversation.scrollTop = conversation.scrollHeight;
}


function buildAgentPayload(text) {
  const payload = {
    question: text
  };

  // Include context when answering a clarification
  if (pendingClarification) {
    payload.original_question =
      pendingClarification.original_question;

    payload.clarification_question =
      pendingClarification.clarification_question;
  }

  return payload;
}


function setLoading(loading) {
  sendButton.disabled = loading;
  input.disabled = loading;
  sendButton.textContent = loading ? '…' : '↑';
  setHistoryBusy(loading);
}

async function sendMessage(text) {
  // This is the handoff point for the UI -> backend architecture.
  // Every chat message is captured here before any backend request is made.
  const payload = buildAgentPayload(text);
  console.groupCollapsed('[Safe AI UI] Chat request captured');
  console.log('Question:', payload.question);
  console.log('Original question:', payload.original_question);
  console.log('Clarification:', payload.clarification_question);
  console.log('Payload ready for backend:', payload);
  console.groupEnd();

  addMessage('user', text);
  setLoading(true);

  try {
    try {
        await ensureConversation();

        // Tell the backend which saved conversation to use.
        payload.conversation_id = activeConversationId;

        await saveMessage('user', text);
    } catch (error) {
      // Do not prevent normal AI queries if the optional history service fails.
      console.error('[Safe AI UI] Chat history initialization failed:', error);
      showHistoryError('Chat history unavailable. This conversation may not be saved.');
    }
    if (!AGENT_API_URL) {
      // UI-only draft: prove that the message reaches the UI logic while the
      // real agent API is still being wired up.
      await new Promise(resolve => setTimeout(resolve, 650));
      const preview = 'I received your request. The security layer will validate the generated data request before approved results are returned.';
      addMessage('assistant', preview);
      await saveMessage('assistant', preview);
      return;
    }

    const response = await csrfFetch(AGENT_API_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    // Session expired or user is not authenticated
    if (response.status === 401) {
      sessionStorage.removeItem('safeAiSession');
      localStorage.removeItem('safeAiSession');

      window.location.replace('login.html');
      return;
    }

    // Handle API rate limiting
    if (response.status === 429) {
        const retryAfter = parseInt(
            response.headers.get('Retry-After') || '60',
            10
        );

        const seconds = Number.isFinite(retryAfter)
            && retryAfter > 0 ? retryAfter : 60;

        const message =
            `You've reached the limit of 5 AI requests per minute. ` +
            `Please try again in ${seconds} seconds.`;

        addMessage('assistant', message);
        await saveMessage('assistant', message, {
            ai_status: 'error'
        });

        return;
    }


    // Handle other HTTP errors
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(
        errorData.detail || `Request failed: ${response.status}`);
    }

    const data = await response.json();

    // Check whether the AI requires clarification
    if (data.status === 'clarification_needed') {

      // Remember the original question and AI clarification
      pendingClarification = {
        original_question: data.original_question,
        clarification_question: data.clarification_question
      };

    } else {

      // Completed or terminated request
      pendingClarification = null;
    }

    // Display and persist the exact response the user sees.
    const assistantText = data.response ?? data.message ?? 'The agent returned no response.';
    addMessage('assistant', assistantText);
    await saveMessage('assistant', assistantText, {
      ai_status: ['success', 'clarification_needed', 'blocked', 'generation_failed'].includes(data.status)
        ? data.status : null,
      original_question: data.status === 'clarification_needed' ? data.original_question : null,
      clarification_question: data.status === 'clarification_needed' ? data.clarification_question : null
    });

  } catch (error) {
    const errorText = 'Your request could not be completed due to a backend processing error. Please try again later.';
    addMessage('assistant', errorText);
    // Record errors too, so reopened chats reflect what really happened.
    await saveMessage('assistant', errorText, {ai_status: 'error'});
    console.error('[Safe AI UI] Backend request failed:', error);
  } finally {
    setLoading(false);
  }
}

form.addEventListener('submit', event => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || sendButton.disabled) return;
  input.value = '';
  input.style.height = 'auto';
  sendMessage(text);
});

// Enter sends the message, Shift + Enter adds a new line
input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        form.requestSubmit();
    }
});


input.addEventListener('input', () => {
  input.style.height = 'auto';
  input.style.height = `${Math.min(input.scrollHeight, 140)}px`;
});

function bindSuggestionButtons() {
  document.querySelectorAll('.suggestion').forEach(button => {
    button.addEventListener('click', () => {
      input.value = button.dataset.prompt;
      input.focus();
      input.dispatchEvent(new Event('input'));
    });
  });
}

bindSuggestionButtons();

newChatBtn.addEventListener('click', startNewChat);

accountButton.addEventListener('click', () => {
  const isOpen = accountButton.getAttribute('aria-expanded') === 'true';
  accountButton.setAttribute('aria-expanded', String(!isOpen));
  accountMenu.hidden = isOpen;
});

document.addEventListener('click', event => {
  if (!event.target.closest('.account-menu-wrap')) {
    accountButton.setAttribute('aria-expanded', 'false');
    accountMenu.hidden = true;
  }
});

console.info('[Safe AI UI] Ready. Chat messages will be captured by sendMessage() and logged to the console.');

// Sign out on the backend before clearing the display-only browser session.
const logoutButton = document.getElementById('logoutButton');
logoutButton?.addEventListener('click', async () => {
  logoutButton.disabled = true;
  try {
    const response = await csrfFetch('/api/logout', {
      method: 'POST',
      credentials: 'same-origin'
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    sessionStorage.removeItem('safeAiSession');
    localStorage.removeItem('safeAiSession');
    window.location.replace('login.html');
  } catch (error) {
    console.error('Sign-out failed:', error);
    alert('Could not sign out. Please try again.');
    logoutButton.disabled = false;
  }
});

// Password changes are handled by the authenticated backend endpoint.
const changePasswordButton = document.getElementById('changePasswordButton');
const changePasswordDialog = document.getElementById('changePasswordDialog');
const changePasswordForm = document.getElementById('changePasswordForm');
const passwordError = document.getElementById('passwordError');
const savePasswordButton = document.getElementById('savePasswordButton');

changePasswordButton?.addEventListener('click', () => {
  accountMenu.hidden = true;
  accountButton.setAttribute('aria-expanded', 'false');
  changePasswordDialog.showModal();
  document.getElementById('currentPassword').focus();
});

document.getElementById('cancelPasswordButton')?.addEventListener('click', () => {
  changePasswordDialog.close();
});

changePasswordDialog?.addEventListener('close', () => {
  changePasswordForm.reset();
  passwordError.hidden = true;
  passwordError.textContent = '';
});

changePasswordForm?.addEventListener('submit', async event => {
  event.preventDefault();
  const oldPassword = document.getElementById('currentPassword').value;
  const newPassword = document.getElementById('newPassword').value;
  const confirmPassword = document.getElementById('confirmPassword').value;
  passwordError.hidden = true;

  if (newPassword.length < 12) {
    passwordError.textContent = 'Your new password must contain at least 12 characters.';
    passwordError.hidden = false;
    return;
  }
  if (newPassword !== confirmPassword) {
    passwordError.textContent = 'The new passwords do not match.';
    passwordError.hidden = false;
    return;
  }

  savePasswordButton.disabled = true;
  try {
    const response = await csrfFetch('/api/change_password', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        old_password: oldPassword,
        new_password: newPassword,
        confirm_password: confirmPassword
      })
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(typeof data.detail === 'string' ? data.detail : `HTTP ${response.status}`);
    }

    // The backend revokes all active sessions after the password is changed.
    sessionStorage.removeItem('safeAiSession');
    localStorage.removeItem('safeAiSession');
    changePasswordForm.reset();
    window.location.replace('login.html');
  } catch (error) {
    passwordError.textContent = error.message || 'Password change failed.';
    passwordError.hidden = false;
  } finally {
    savePasswordButton.disabled = false;
  }
});