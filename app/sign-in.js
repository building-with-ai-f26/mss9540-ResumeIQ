'use strict';

const emailForm = document.getElementById('email-form');
const emailInput = document.getElementById('email');
const signOut = document.getElementById('sign-out');
const status = document.getElementById('account-status');
const workspace = document.getElementById('workspace-link');

async function auth(action, body) {
  const options = body ? {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  } : {};
  const response = await fetch('/api/auth/' + action, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Sign-in is temporarily unavailable.');
  return result;
}

function showAccount(configured, signedIn) {
  emailInput.value = '';
  emailForm.hidden = !configured || signedIn;
  signOut.hidden = !signedIn;
  workspace.textContent = signedIn ? 'Open workspace' : 'Continue as guest';
  status.textContent = signedIn ? 'You are signed in.' :
    configured ? '' : 'Sign-in is unavailable. You can continue as a guest.';
}

async function withButton(button, action) {
  button.disabled = true;
  status.textContent = '';
  try {
    await action();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

emailForm.addEventListener('submit', event => {
  event.preventDefault();
  withButton(emailForm.querySelector('button'), async () => {
    await auth('send-link', {email: emailInput.value.trim()});
    status.textContent = 'Check your inbox and open the sign-in link in this browser.';
  });
});

signOut.addEventListener('click', () => withButton(signOut, async () => {
  await auth('sign-out', {});
  showAccount(true, false);
}));

async function initialize() {
  const params = new URLSearchParams(location.search);
  const code = params.get('code');
  const linkError = params.has('error');
  if (location.search || location.hash) history.replaceState(null, '', '/sign-in');
  const result = await auth('status');
  showAccount(result.configured, result.signed_in);
  if (code) {
    emailForm.hidden = true;
    try {
      await auth('exchange', {code});
      showAccount(true, true);
    } catch (error) {
      showAccount(result.configured, result.signed_in);
      status.textContent = error.message;
    }
  } else if (linkError) {
    status.textContent = 'This sign-in link has expired or could not be used. Request a new one.';
  }
}

initialize().catch(() => showAccount(false, false));
