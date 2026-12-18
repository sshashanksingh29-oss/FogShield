const AUTH_MODE = import.meta.env.VITE_AUTH_MODE || 'local';
const POOL_ID = import.meta.env.VITE_COGNITO_USER_POOL_ID || '';
const CLIENT_ID = import.meta.env.VITE_COGNITO_CLIENT_ID || '';

export const isLocalAuthMode = () => AUTH_MODE !== 'cognito' || !POOL_ID || !CLIENT_ID;

async function getCognitoSdkAndPool() {
  if (!POOL_ID || !CLIENT_ID) {
    throw new Error('Cognito User Pool environment variables are not configured.');
  }
  const sdk = await import('amazon-cognito-identity-js');
  const pool = new sdk.CognitoUserPool({ UserPoolId: POOL_ID, ClientId: CLIENT_ID });
  return { sdk, pool };
}

export function demoSignIn(email = 'demo.traveller@fogshield.local', name = 'Winter Traveller') {
  const user = {
    userId: 'demo-user-1',
    email,
    name,
    token: 'demo-demo-user-1',
    isDemo: true,
  };
  try {
    window.localStorage?.setItem('fogshield_user', JSON.stringify(user));
  } catch {
    // ignore storage errors
  }
  return user;
}

export function getStoredUser() {
  try {
    const raw = window.localStorage?.getItem('fogshield_user');
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function clearStoredUser() {
  try {
    window.localStorage?.removeItem('fogshield_user');
  } catch {
    // ignore storage errors
  }
}

export async function cognitoSignIn(email, password) {
  if (isLocalAuthMode()) {
    return demoSignIn(email, email.split('@')[0]);
  }
  const { sdk, pool } = await getCognitoSdkAndPool();
  return new Promise((resolve, reject) => {
    const cognitoUser = new sdk.CognitoUser({ Username: email, Pool: pool });
    const details = new sdk.AuthenticationDetails({ Username: email, Password: password });
    cognitoUser.authenticateUser(details, {
      onSuccess: (session) => {
        const idToken = session.getIdToken();
        const payload = idToken.decodePayload();
        const user = {
          userId: payload.sub,
          email: payload.email || email,
          name: payload.name || email.split('@')[0],
          token: idToken.getJwtToken(),
          isDemo: false,
        };
        try {
          window.localStorage?.setItem('fogshield_user', JSON.stringify(user));
        } catch {
          // ignore storage errors
        }
        resolve(user);
      },
      onFailure: (err) => reject(err),
    });
  });
}

export async function cognitoSignUp(email, password, name) {
  if (isLocalAuthMode()) {
    return { needsConfirmation: false, user: demoSignIn(email, name) };
  }
  const { sdk, pool } = await getCognitoSdkAndPool();
  return new Promise((resolve, reject) => {
    const attrs = [new sdk.CognitoUserAttribute({ Name: 'name', Value: name || '' })];
    pool.signUp(email, password, attrs, null, (err, result) => {
      if (err) return reject(err);
      resolve({ needsConfirmation: !result?.userConfirmed, username: email });
    });
  });
}

export async function cognitoConfirmSignUp(email, code) {
  if (isLocalAuthMode()) return true;
  const { sdk, pool } = await getCognitoSdkAndPool();
  return new Promise((resolve, reject) => {
    const cognitoUser = new sdk.CognitoUser({ Username: email, Pool: pool });
    cognitoUser.confirmRegistration(code, true, (err) => {
      if (err) return reject(err);
      resolve(true);
    });
  });
}
