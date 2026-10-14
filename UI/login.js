const loginForm = document.getElementById('loginForm');
const usernameInput = document.getElementById('username');
const passwordInput = document.getElementById('password');
const errorMessage = document.getElementById('formError');

// Demo-only authentication. Replace this with a backend authentication endpoint
// before using real accounts or sensitive data.
document.getElementById('togglePassword').addEventListener('click', () => {
  const showing = passwordInput.type === 'text';
  passwordInput.type = showing ? 'password' : 'text';
  document.getElementById('togglePassword').setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
});

document.getElementById('forgotLink').addEventListener('click', (event) => {
  event.preventDefault();
  errorMessage.textContent = 'Password recovery is not connected in this prototype. Contact your system administrator.';
  errorMessage.hidden = false;
});

document.getElementById('microsoftButton').addEventListener('click', () => {
  errorMessage.textContent = 'Microsoft sign-in requires an organization identity provider and is not configured yet.';
  errorMessage.hidden = false;
});

loginForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const username = usernameInput.value.trim();
    const password = passwordInput.value;

    if (!username || !password) {
        errorMessage.textContent = 'Enter both your username and password.';
        errorMessage.hidden = false;
        return};

    try{
        const response = await fetch('/api/login',{
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({username, password})
        });
        if (!response.ok) {
            errorMessage.textContent = 'Invalid username or password.';
            errorMessage.hidden = false;
            return;
        }
        const data = await response.json();

    }catch (error) {
        errorMessage.textContent = 'Unable to connect to the server.';
        errorMessage.hidden = false;
        console.error('Login error:', error);
        return;
    }

  const accountName = username.includes('@') ? username.split('@')[0].replace(/[._-]+/g, ' ') : username;
  const displayName = accountName.split(' ').filter(Boolean).map(part => part.charAt(0).toUpperCase() + part.slice(1)).join(' ') || 'Safe AI User';
  const session = {
    authenticated: true,
    account: displayName,
    role: 'Analyst',
    environment: 'Sandbox',
    database: 'Pagila replica',
    productionAccess: false,
    signedInAt: new Date().toISOString()
  };
  const storage = document.getElementById('remember').checked ? localStorage : sessionStorage;
  storage.setItem('safeAiSession', JSON.stringify(session));
  // Remove stale session from the other storage type.
  (storage === localStorage ? sessionStorage : localStorage).removeItem('safeAiSession');
  window.location.href = 'index.html';
});
