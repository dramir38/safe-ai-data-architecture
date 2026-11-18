const loginForm = document.getElementById('loginForm');
const usernameInput = document.getElementById('username');
const passwordInput = document.getElementById('password');
const errorMessage = document.getElementById('formError');
const passwordChangeModal = document.getElementById('passwordChangeModal');

// Open the required password change popup
function openPasswordChangeModal() {
    if (!passwordChangeModal.open) {
        passwordChangeModal.showModal();
    }
}

// Prevent the popup from closing with Escape
passwordChangeModal.addEventListener('cancel', (event) => {
    event.preventDefault();
});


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


loginForm.addEventListener('submit', async (event) => {
    event.preventDefault();

    const username = usernameInput.value.trim();
    const password = passwordInput.value;

    errorMessage.hidden = true;
    errorMessage.style.color = '';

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

    if (response.status === 423) {
        const lockout = await response.json().catch(() => ({}));
        errorMessage.textContent = lockout.detail ||
            'This account is locked after too many failed login attempts. Contact an administrator to unlock it and reset your password.';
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


    // Step 5: Check whether a password change is required
    if (data.must_change_password === true) {
        localStorage.removeItem('safeAiSession');
        sessionStorage.removeItem('safeAiSession');

        openPasswordChangeModal();
        return;
    }


    // Step 6: Save frontend display information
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

    // Step 7: Normal login
    window.location.href = 'index.html';
});


// Check for an existing session requiring a password change
async function checkPasswordChangeRequirement() {
    try {
        const response = await fetch('/api/me', {
            credentials: 'same-origin'
        });

        if (!response.ok) return;

        const user = await response.json();

        if (user.must_change_password === true) {
            openPasswordChangeModal();
        }

    } catch (error) {
        console.error('Unable to check password status:', error);
    }
}

checkPasswordChangeRequirement();


const passwordChangeForm = document.getElementById('passwordChangeForm');
const passwordChangeError = document.getElementById('passwordChangeError');
const savePasswordBtn = document.getElementById('savePasswordBtn');

// Handle password change submission
passwordChangeForm.addEventListener('submit', async (event) => {
    event.preventDefault();

    const oldPassword = document.getElementById('currentPassword').value;
    const newPassword = document.getElementById('newPassword').value;
    const confirmPassword = document.getElementById('confirmPassword').value;

    passwordChangeError.hidden = true;

    // Validate password confirmation
    if (newPassword !== confirmPassword) {
        passwordChangeError.textContent = 'New passwords do not match.';
        passwordChangeError.hidden = false;
        return;
    }

    // Prevent multiple submissions
    savePasswordBtn.disabled = true;

    try {
        const response = await csrfFetch('/api/change_password', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            credentials: 'same-origin',
            body: JSON.stringify({
                old_password: oldPassword,
                new_password: newPassword,
                confirm_password: confirmPassword
            })
        });

        const data = await response.json();

        if (!response.ok) {
            passwordChangeError.textContent =
                data.detail || 'Unable to change password.';
            passwordChangeError.hidden = false;
            return;
        }

        // Password successfully updated
        passwordChangeForm.reset();
        passwordChangeModal.close();

        // Clear saved frontend display information
        localStorage.removeItem('safeAiSession');
        sessionStorage.removeItem('safeAiSession');

        // Return to login form
        loginForm.reset();
        errorMessage.textContent =
            'Password updated successfully. Please sign in with your new password.';
        errorMessage.style.color = '#9fe0b4';
        errorMessage.hidden = false;

    } catch (error) {
        console.error('Password change request failed:', error);

        passwordChangeError.textContent =
            'Unable to connect to the server.';
        passwordChangeError.hidden = false;

    } finally {
        savePasswordBtn.disabled = false;
    }
});

// Allow users to cancel password setup by signing out
document.getElementById('passwordChangeSignOut')
    .addEventListener('click', async () => {

        try {
            const response = await csrfFetch('/api/logout', {
                method: 'POST',
                credentials: 'same-origin'
            });

            if (!response.ok) {
                throw new Error('Logout failed.');
            }

            localStorage.removeItem('safeAiSession');
            sessionStorage.removeItem('safeAiSession');

            passwordChangeForm.reset();
            passwordChangeModal.close();
            loginForm.reset();

            errorMessage.hidden = true;

        } catch (error) {
            passwordChangeError.textContent =
                'Unable to sign out. Please try again.';
            passwordChangeError.hidden = false;
        }
    });
