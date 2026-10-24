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

    errorMessage.hidden = true;

    if (!username || !password) {
        errorMessage.textContent = 'Enter both your username and password.';
        errorMessage.hidden = false;
        return;
    }

    // Step 1: Contact the backend
    let response;

    try {
        response = await fetch('/api/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            credentials: 'same-origin',
            body: JSON.stringify({ username, password })
        });

    } catch (error) {
        console.error('Backend connection error:', error);

        errorMessage.textContent = 'Unable to connect to the server.';
        errorMessage.hidden = false;
        return;
    }

    // Step 2: Check response status
    console.log('Login HTTP status:', response.status);

    if (response.status === 401) {
        errorMessage.textContent = 'Invalid username or password.';
        errorMessage.hidden = false;
        return;
    }

    if (!response.ok) {
        console.error('Login request failed:', response.status);

        errorMessage.textContent = 'The login service encountered an error.';
        errorMessage.hidden = false;
        return;
    }

    // Step 3: Read backend response
    let data;

    try {
        data = await response.json();
    } catch (error) {
        console.error('Invalid backend JSON response:', error);

        errorMessage.textContent = 'Invalid response from the server.';
        errorMessage.hidden = false;
        return;
    }

    // Step 4: Verify successful authentication
    if (data.authenticated !== true) {
        errorMessage.textContent = 'Authentication could not be verified.';
        errorMessage.hidden = false;
        return;
    }

    // Step 5: Save frontend display information
    const accountName = data.username.includes('@')
        ? data.username.split('@')[0].replace(/[._-]+/g, ' ')
        : data.username;

    const displayName = accountName
        .split(' ')
        .filter(Boolean)
        .map(part =>
            part.charAt(0).toUpperCase() + part.slice(1)
        )
        .join(' ') || 'Safe AI User';

    const session = {
        authenticated: true,
        account: displayName,
        role: data.role,
        environment: 'Sandbox',
        database: 'Pagila replica',
        productionAccess: false,
        signedInAt: new Date().toISOString()
    };

    const storage = document.getElementById('remember').checked
        ? localStorage
        : sessionStorage;

    storage.setItem('safeAiSession', JSON.stringify(session));

    (storage === localStorage
        ? sessionStorage
        : localStorage
    ).removeItem('safeAiSession');

    // Step 6: Redirect authenticated user
    window.location.href = 'index.html';
});

