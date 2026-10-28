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
        // Generate avatar initials from authenticated username
        const username = user.username || 'Safe AI User';

        const initials = username
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map(part => part.charAt(0).toUpperCase())
            .join('');

        document.getElementById('accountAvatar').textContent = initials;

        // Display admin navigation only for administrators
        const isAdmin =
            String(user.role || '').toLowerCase() === 'admin';

        document.getElementById('adminNav').hidden = !isAdmin;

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
    if (!AGENT_API_URL) {
      // UI-only draft: prove that the message reaches the UI logic while the
      // real agent API is still being wired up.
      await new Promise(resolve => setTimeout(resolve, 650));
      addMessage('assistant', 'I received your request. The security layer will validate the generated data request before approved results are returned.');
      return;
    }

    const response = await fetch(AGENT_API_URL, {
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

    // Display the AI response
    addMessage(
      'assistant',
      data.response ?? data.message ?? 'The agent returned no response.'
    );

  } catch (error) {
    addMessage('assistant', 'Your request could not be completed due to a backend processing error. Please try again later.');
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

newChatBtn.addEventListener('click', () => {
  pendingClarification = null;
  conversation.innerHTML = `
    <div class="welcome" id="welcomeState">
      <div class="welcome-icon">✦</div>
      <h2>How can I help with your data?</h2>
      <p>Ask a question in plain language. The agent will generate a request, validate it through the security layer, and return only approved data.</p>
      <div class="suggestions">
        <button class="suggestion" data-prompt="Show me the top 5 customers by total payment amount."><span>↗</span><div><strong>Top customers</strong><small>Find the highest-value customers</small></div></button>
        <button class="suggestion" data-prompt="How many rentals were made in each month?"><span>▥</span><div><strong>Rental activity</strong><small>Summarize rentals by month</small></div></button>
        <button class="suggestion" data-prompt="Show me the number of films in each category."><span>◫</span><div><strong>Category breakdown</strong><small>Explore available categories</small></div></button>
      </div>
    </div>`;
  bindSuggestionButtons();
  input.focus();
});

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
    const response = await fetch('/api/logout', {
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
    const response = await fetch('/api/change_password', {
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

