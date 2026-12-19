const SESSION_ENDPOINT = '/api/session';
const LOGOUT_ENDPOINT = '/auth/logout';
const PREVIEW_CREDENTIALS_ENDPOINT = '/api/preview/login-credentials';
const PREVIEW_LOGIN_ENDPOINT = '/api/preview/login';

function sessionUrl(signInOutcome) {
  if (!signInOutcome) {
    return SESSION_ENDPOINT;
  }

  const params = new URLSearchParams({ signin: signInOutcome });
  return `${SESSION_ENDPOINT}?${params.toString()}`;
}

export async function getSession({ signInOutcome, signal } = {}) {
  const response = await fetch(sessionUrl(signInOutcome), {
    cache: 'no-store',
    credentials: 'same-origin',
    signal,
  });

  if (response.status === 401) {
    return { authenticated: false, unauthorized: true };
  }

  if (!response.ok) {
    throw new Error('Session is unavailable.');
  }

  return response.json();
}

export async function getPreviewCredentials({ signal } = {}) {
  const response = await fetch(PREVIEW_CREDENTIALS_ENDPOINT, {
    cache: 'no-store',
    credentials: 'same-origin',
    signal,
  });

  if (!response.ok) {
    return null;
  }

  return response.json();
}

export async function submitPreviewLogin({ email, password }) {
  const response = await fetch(PREVIEW_LOGIN_ENDPOINT, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'same-origin',
    body: JSON.stringify({ email, password }),
  });

  if (!response.ok) {
    throw new Error('Invalid email or password.');
  }

  return response.json();
}

export async function submitLogout(csrfProof) {
  const body = new URLSearchParams({ csrf_proof: csrfProof ?? '' });
  const response = await fetch(LOGOUT_ENDPOINT, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
      'x-csrf-proof': csrfProof ?? '',
    },
    credentials: 'same-origin',
    body,
  });

  if (!response.ok && response.status !== 0) {
    throw new Error('Sign out failed.');
  }

  return response;
}
