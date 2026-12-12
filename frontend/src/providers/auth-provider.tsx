import * as React from "react";

import {
  AUTH_EXPIRED_EVENT,
  changePassword as changePasswordRequest,
  clearStoredSession,
  deleteAccount as deleteAccountRequest,
  fetchCurrentUser,
  getStoredUser,
  hasStoredToken,
  requestPasswordReset as requestPasswordResetRequest,
  resetPassword as resetPasswordRequest,
  signIn as signInRequest,
  signOut as signOutRequest,
  signUp as signUpRequest,
} from "@/lib/auth";
import type { AuthUser, ForgotPasswordResponse } from "@/types";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, fullName: string) => Promise<void>;
  signOut: () => Promise<void>;
  deleteAccount: () => Promise<void>;
  requestPasswordReset: (email: string) => Promise<ForgotPasswordResponse>;
  resetPassword: (token: string, newPassword: string) => Promise<void>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<AuthUser | null>(() => getStoredUser());
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    let active = true;

    const handleExpired = () => {
      if (active) {
        setUser(null);
        setLoading(false);
      }
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, handleExpired);

    if (!hasStoredToken()) {
      setLoading(false);
      return () => {
        active = false;
        window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpired);
      };
    }

    fetchCurrentUser()
      .then((next) => {
        if (active) setUser(next);
      })
      .catch(() => {
        clearStoredSession();
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpired);
    };
  }, []);

  const signIn = React.useCallback(async (email: string, password: string) => {
    setUser(await signInRequest(email, password));
  }, []);

  const signUp = React.useCallback(
    async (email: string, password: string, fullName: string) => {
      setUser(await signUpRequest(email, password, fullName));
    },
    [],
  );

  const signOut = React.useCallback(async () => {
    try {
      await signOutRequest();
    } finally {
      setUser(null);
    }
  }, []);

  const deleteAccount = React.useCallback(async () => {
    await deleteAccountRequest();
    setUser(null);
  }, []);

  const requestPasswordReset = React.useCallback(async (email: string) => {
    return requestPasswordResetRequest(email);
  }, []);

  const resetPassword = React.useCallback(async (token: string, newPassword: string) => {
    setUser(await resetPasswordRequest(token, newPassword));
  }, []);

  const changePassword = React.useCallback(
    async (currentPassword: string, newPassword: string) => {
      await changePasswordRequest(currentPassword, newPassword);
    },
    [],
  );

  const value: AuthContextValue = {
    user,
    loading,
    signIn,
    signUp,
    signOut,
    deleteAccount,
    requestPasswordReset,
    resetPassword,
    changePassword,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = React.useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}

export function getUserDisplayName(user: AuthUser | null): string {
  if (!user) return "";
  if (user.full_name?.trim()) return user.full_name.trim();
  return user.email?.split("@")[0] ?? "Learner";
}
