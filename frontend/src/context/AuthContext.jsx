import { createContext, useContext, useState } from 'react';
import {
  clearStoredUser,
  cognitoConfirmSignUp,
  cognitoSignIn,
  cognitoSignUp,
  demoSignIn,
  getStoredUser,
  isLocalAuthMode,
} from '../services/authService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getStoredUser());

  const login = async (email, password) => {
    const u = await cognitoSignIn(email, password);
    setUser(u);
    return u;
  };

  const loginDemo = () => {
    const u = demoSignIn();
    setUser(u);
    return u;
  };

  const register = async (email, password, name) => {
    const res = await cognitoSignUp(email, password, name);
    if (res.user) setUser(res.user);
    return res;
  };

  const verifyEmail = async (email, code) => cognitoConfirmSignUp(email, code);

  const logout = () => {
    clearStoredUser();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLocalAuth: isLocalAuthMode(),
        login,
        loginDemo,
        register,
        verifyEmail,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
