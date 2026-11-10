
/*
 * CSRF-protected API requests
 *
 * Retrieves a session-bound CSRF token and attaches
 * it to requests that modify application data.
 */
async function csrfFetch(path, options = {}) {

    // Step 1: Only allow requests to our own API
    const url = new URL(path, window.location.origin);

    if (
        url.origin !== window.location.origin ||
        !url.pathname.startsWith('/api/')
    ) {
        throw new Error('Invalid API destination.');
    }

    // Step 2: Identify the request method
    const method = (options.method || 'GET').toUpperCase();

    if (!['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
        throw new Error('Use regular fetch for read-only requests.');
    }

    // Step 3: Request a CSRF token
    const tokenResponse = await fetch('/api/csrf-token', {
        method: 'GET',
        credentials: 'same-origin',
        cache: 'no-store'
    });

    if (!tokenResponse.ok) {
        throw new Error('Unable to retrieve CSRF token. Please sign in again.');
    }

    const data = await tokenResponse.json();

    if (!data.csrf_token) {
        throw new Error('CSRF token missing.');
    }

    // Step 4: Attach the token to the request headers
    const headers = new Headers(options.headers || {});

    headers.set('X-CSRF-Token', data.csrf_token);

    // Step 5: Send the original API request
    return fetch(url.pathname + url.search, {
        ...options,
        method,
        headers,
        credentials: 'same-origin'
    });
}