import * as React from "react";

import { getApiErrorMessage } from "@/lib/api";
import { fetchProfile, patchProfile } from "@/lib/career-api";
import { useAuth } from "@/providers/auth-provider";
import type { Profile, ProfileUpdate } from "@/types";

interface ProfileContextValue {
  profile: Profile | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  saveProfile: (payload: ProfileUpdate) => Promise<Profile>;
}

const ProfileContext = React.createContext<ProfileContextValue | null>(null);

export function ProfileProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [profile, setProfile] = React.useState<Profile | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(
    async (showLoading = true) => {
      if (!user) {
        setProfile(null);
        setLoading(false);
        return;
      }
      if (showLoading) setLoading(true);
      setError(null);
      try {
        const next = await fetchProfile();
        setProfile(next);
      } catch (err) {
        setError(getApiErrorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [user],
  );

  React.useEffect(() => {
    void load();
  }, [load]);

  const saveProfile = React.useCallback(async (payload: ProfileUpdate) => {
    const next = await patchProfile(payload);
    setProfile(next);
    setError(null);
    return next;
  }, []);

  const refresh = React.useCallback(async () => {
    await load(false);
  }, [load]);

  const value = React.useMemo(
    () => ({ profile, loading, error, refresh, saveProfile }),
    [profile, loading, error, refresh, saveProfile],
  );

  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfile(): ProfileContextValue {
  const context = React.useContext(ProfileContext);
  if (!context) throw new Error("useProfile must be used inside ProfileProvider");
  return context;
}
