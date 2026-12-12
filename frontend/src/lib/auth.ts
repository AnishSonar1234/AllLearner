import { api } from "@/lib/api";
import {
  clearStoredSession,
  getStoredToken,
  storeSession,
} from "@/lib/auth-storage";
import type { AuthTokenResponse, AuthUser, ForgotPasswordResponse } from "@/types";

export {
  AUTH_EXPIRED_EVENT,
  clearStoredSession,
  getStoredUser,
  hasStoredToken,
} from "@/lib/auth-storage";

function saveSession(response: AuthTokenResponse): AuthUser {
  storeSession(response.access_token, response.user);
  return response.user;
}

export async function signIn(email: string, password: string): Promise<AuthUser> {
  const { data } = await api.post<AuthTokenResponse>("/auth/login", {
    email: email.trim(),
    password,
  });
  return saveSession(data);
}

export async function signUp(
  email: string,
  password: string,
  fullName: string,
): Promise<AuthUser> {
  const { data } = await api.post<AuthTokenResponse>("/auth/register", {
    email: email.trim(),
    password,
    full_name: fullName.trim(),
  });
  return saveSession(data);
}

export async function signOut(): Promise<void> {
  try {
    if (getStoredToken()) {
      await api.post("/auth/logout");
    }
  } finally {
    clearStoredSession();
  }
}

export async function fetchCurrentUser(): Promise<AuthUser> {
  const { data } = await api.get<AuthUser>("/auth/me");
  return data;
}

export async function requestPasswordReset(email: string): Promise<ForgotPasswordResponse> {
  const { data } = await api.post<ForgotPasswordResponse>("/auth/forgot-password", {
    email: email.trim(),
  });
  return data;
}

export async function resetPassword(token: string, newPassword: string): Promise<AuthUser> {
  const { data } = await api.post<AuthTokenResponse>("/auth/reset-password", {
    token,
    new_password: newPassword,
  });
  return saveSession(data);
}

export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  await api.post("/auth/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  });
}

export async function deleteAccount(): Promise<void> {
  await api.delete("/auth/me");
  clearStoredSession();
}
