import * as React from "react";
import {
  AlertCircle,
  Loader2,
  LogOut,
  Monitor,
  Moon,
  Save,
  ShieldCheck,
  Sun,
  Trash2,
  UserCog,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { PageError } from "@/components/state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import { cn, initials, splitSkills } from "@/lib/utils";
import { getUserDisplayName, useAuth } from "@/providers/auth-provider";
import { useProfile } from "@/providers/profile-provider";
import { useTheme } from "@/providers/theme-provider";

interface ProfileFormState {
  fullName: string;
  headline: string;
  targetRole: string;
  location: string;
  bio: string;
  avatarUrl: string;
  skills: string;
}

const EMPTY_FORM: ProfileFormState = {
  fullName: "",
  headline: "",
  targetRole: "",
  location: "",
  bio: "",
  avatarUrl: "",
  skills: "",
};

const THEMES = [
  { value: "light" as const, label: "Light", icon: Sun },
  { value: "dark" as const, label: "Dark", icon: Moon },
  { value: "system" as const, label: "System", icon: Monitor },
];

export function SettingsPage() {
  useDocumentTitle("Settings");
  const navigate = useNavigate();
  const { user, signOut, changePassword, deleteAccount } = useAuth();
  const { profile, loading, error, saveProfile } = useProfile();
  const { theme, setTheme } = useTheme();

  const [form, setForm] = React.useState<ProfileFormState>(EMPTY_FORM);
  const [saving, setSaving] = React.useState(false);
  const [saveError, setSaveError] = React.useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [passwordSaving, setPasswordSaving] = React.useState(false);
  const [passwordError, setPasswordError] = React.useState<string | null>(null);
  const [signingOut, setSigningOut] = React.useState(false);
  const [deletingAccount, setDeletingAccount] = React.useState(false);

  React.useEffect(() => {
    if (!profile) return;
    setForm({
      fullName: profile.full_name,
      headline: profile.headline,
      targetRole: profile.target_role,
      location: profile.location,
      bio: profile.bio,
      avatarUrl: profile.avatar_url ?? "",
      skills: profile.skills.join(", "),
    });
  }, [profile]);

  const displayName = profile?.full_name || getUserDisplayName(user);
  const email = profile?.email || user?.email || "";
  const avatarUrl = form.avatarUrl || profile?.avatar_url || undefined;

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaveError(null);
    if (form.avatarUrl && !/^https?:\/\//i.test(form.avatarUrl.trim())) {
      setSaveError("Avatar URL must start with http:// or https://");
      return;
    }
    setSaving(true);
    try {
      await saveProfile({
        full_name: form.fullName.trim(),
        headline: form.headline.trim(),
        target_role: form.targetRole.trim(),
        location: form.location.trim(),
        bio: form.bio.trim(),
        avatar_url: form.avatarUrl.trim() || null,
        skills: splitSkills(form.skills),
      });
      toast.success("Profile saved");
    } catch (err) {
      setSaveError(getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handlePasswordUpdate = async (event: React.FormEvent) => {
    event.preventDefault();
    setPasswordError(null);
    if (!currentPassword) {
      setPasswordError("Enter your current password.");
      return;
    }
    if (newPassword.length < 8) {
      setPasswordError("Use at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("Passwords do not match.");
      return;
    }
    setPasswordSaving(true);
    try {
      await changePassword(currentPassword, newPassword);
      toast.success("Password updated");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setPasswordError(err instanceof Error ? err.message : "Could not update password.");
    } finally {
      setPasswordSaving(false);
    }
  };

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await signOut();
      toast.success("Signed out");
      navigate("/login", { replace: true });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not sign out");
    } finally {
      setSigningOut(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (
      !window.confirm(
        "Permanently delete your account, profile, resumes, roadmaps and calendar events? This cannot be undone.",
      )
    ) {
      return;
    }
    setDeletingAccount(true);
    try {
      await deleteAccount();
      toast.success("Account deleted");
      navigate("/", { replace: true });
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setDeletingAccount(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Keep your profile honest and current — it powers job matches, skill gaps and roadmap quality."
      />

      {error && (
        <PageError title="Could not load your profile" message={error} />
      )}

      <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UserCog className="h-4 w-4" /> Profile
            </CardTitle>
            <CardDescription>
              These details are used across the app. Nothing here is public by default.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="space-y-4">
                <div className="flex items-center gap-4">
                  <Skeleton className="h-16 w-16 rounded-full" />
                  <Skeleton className="h-10 w-48" />
                </div>
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-24 w-full" />
              </div>
            ) : (
              <form onSubmit={handleSave} className="space-y-5">
                <div className="flex items-center gap-4">
                  <Avatar className="h-16 w-16">
                    {avatarUrl && <AvatarImage src={avatarUrl} alt={displayName || "Profile"} />}
                    <AvatarFallback className="text-lg">
                      {initials(displayName, email)}
                    </AvatarFallback>
                  </Avatar>
                  <div className="min-w-0">
                    <p className="truncate text-base font-semibold">{displayName || "Your profile"}</p>
                    <p className="truncate text-sm text-muted-foreground">{email}</p>
                    <Badge variant="secondary" className="mt-1">
                      {profile?.skills.length ?? 0} skills
                    </Badge>
                  </div>
                </div>

                <Separator />

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="settings-name">Full name</Label>
                    <Input
                      id="settings-name"
                      value={form.fullName}
                      onChange={(event) =>
                        setForm((prev) => ({ ...prev, fullName: event.target.value }))
                      }
                      placeholder="Your name"
                      maxLength={120}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="settings-headline">Headline</Label>
                    <Input
                      id="settings-headline"
                      value={form.headline}
                      onChange={(event) =>
                        setForm((prev) => ({ ...prev, headline: event.target.value }))
                      }
                      placeholder="e.g. Frontend developer focused on accessible UI"
                      maxLength={160}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="settings-role">Target role</Label>
                    <Input
                      id="settings-role"
                      value={form.targetRole}
                      onChange={(event) =>
                        setForm((prev) => ({ ...prev, targetRole: event.target.value }))
                      }
                      placeholder="e.g. Frontend Developer"
                      maxLength={120}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="settings-location">Location</Label>
                    <Input
                      id="settings-location"
                      value={form.location}
                      onChange={(event) =>
                        setForm((prev) => ({ ...prev, location: event.target.value }))
                      }
                      placeholder="e.g. Remote, India"
                      maxLength={120}
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="settings-avatar">Avatar URL</Label>
                  <Input
                    id="settings-avatar"
                    value={form.avatarUrl}
                    onChange={(event) =>
                      setForm((prev) => ({ ...prev, avatarUrl: event.target.value }))
                    }
                    placeholder="https://example.com/avatar.png"
                    maxLength={500}
                  />
                  <p className="text-xs text-muted-foreground">
                    Must be a public http(s) image URL. Leave blank to use initials.
                  </p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="settings-bio">Short bio</Label>
                  <Textarea
                    id="settings-bio"
                    value={form.bio}
                    onChange={(event) =>
                      setForm((prev) => ({ ...prev, bio: event.target.value }))
                    }
                    placeholder="Two or three lines about your background, direction and what you are building."
                    maxLength={2000}
                    className="min-h-[100px]"
                  />
                  <p className="text-xs text-muted-foreground">{form.bio.length}/2000 characters</p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="settings-skills">Skills</Label>
                  <Textarea
                    id="settings-skills"
                    value={form.skills}
                    onChange={(event) =>
                      setForm((prev) => ({ ...prev, skills: event.target.value }))
                    }
                    placeholder="React, TypeScript, SQL, Figma, communication"
                    className="min-h-[72px]"
                  />
                  <p className="text-xs text-muted-foreground">
                    Separate with commas. We canonicalise common aliases for matching.{" "}
                    {splitSkills(form.skills).length}/50
                  </p>
                </div>

                {saveError && (
                  <Alert variant="destructive">
                    <AlertCircle className="h-4 w-4" />
                    <AlertTitle>Could not save profile</AlertTitle>
                    <AlertDescription>{saveError}</AlertDescription>
                  </Alert>
                )}

                <div className="flex items-center gap-2">
                  <Button type="submit" disabled={saving}>
                    {saving ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" /> Saving...
                      </>
                    ) : (
                      <>
                        <Save className="h-4 w-4" /> Save profile
                      </>
                    )}
                  </Button>
                  {profile && (
                    <span className="text-xs text-muted-foreground">
                      Updated {new Date(profile.updated_at).toLocaleDateString()}
                    </span>
                  )}
                </div>
              </form>
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Appearance</CardTitle>
              <CardDescription>Choose how the workspace looks.</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-3 gap-2">
                {THEMES.map((option) => (
                  <button
                    key={option.value}
                    type="button"
                    onClick={() => setTheme(option.value)}
                    className={cn(
                      "flex flex-col items-center gap-1.5 rounded-lg border p-3 text-xs font-medium transition-colors",
                      theme === option.value
                        ? "border-primary/50 bg-primary/5 text-primary"
                        : "hover:bg-accent",
                    )}
                    aria-pressed={theme === option.value}
                  >
                    <option.icon className="h-4 w-4" />
                    {option.label}
                  </button>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldCheck className="h-4 w-4" /> Account
              </CardTitle>
              <CardDescription>
                Accounts and password hashes are stored in Neon PostgreSQL. No third-party
                identity provider is used.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1 text-sm">
                <p className="text-muted-foreground">Signed in as</p>
                <p className="truncate font-medium">{email || "Unknown email"}</p>
                {user?.last_sign_in_at && (
                  <p className="text-xs text-muted-foreground">
                    Last sign-in {new Date(user.last_sign_in_at).toLocaleString()}
                  </p>
                )}
              </div>

              <Separator />

              <form onSubmit={handlePasswordUpdate} className="space-y-3">
                <p className="text-sm font-medium">Change password</p>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-current-password">Current password</Label>
                  <Input
                    id="settings-current-password"
                    type="password"
                    autoComplete="current-password"
                    value={currentPassword}
                    onChange={(event) => setCurrentPassword(event.target.value)}
                    placeholder="Your current password"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-new-password">New password</Label>
                  <Input
                    id="settings-new-password"
                    type="password"
                    autoComplete="new-password"
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    placeholder="At least 8 characters"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-confirm-password">Confirm password</Label>
                  <Input
                    id="settings-confirm-password"
                    type="password"
                    autoComplete="new-password"
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                    placeholder="Repeat new password"
                  />
                </div>
                {passwordError && (
                  <Alert variant="destructive">
                    <AlertDescription>{passwordError}</AlertDescription>
                  </Alert>
                )}
                <Button
                  type="submit"
                  variant="outline"
                  size="sm"
                  disabled={passwordSaving || !newPassword}
                  className="w-full"
                >
                  {passwordSaving ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" /> Updating...
                    </>
                  ) : (
                    "Update password"
                  )}
                </Button>
              </form>

              <Separator />

              <div className="space-y-2">
                <Button
                  variant="outline"
                  className="w-full justify-start"
                  onClick={() => void handleSignOut()}
                  disabled={signingOut || deletingAccount}
                >
                  {signingOut ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <LogOut className="h-4 w-4" />
                  )}
                  Sign out
                </Button>
                <Button
                  variant="outline"
                  className="w-full justify-start border-destructive/30 text-destructive hover:bg-destructive/10 hover:text-destructive"
                  onClick={() => void handleDeleteAccount()}
                  disabled={signingOut || deletingAccount}
                >
                  {deletingAccount ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Trash2 className="h-4 w-4" />
                  )}
                  Delete account
                </Button>
              </div>
            </CardContent>
          </Card>

          <div className="rounded-xl border bg-muted/30 p-4 text-xs leading-relaxed text-muted-foreground">
            <p className="font-medium text-foreground">Your data</p>
            <p className="mt-1">
              Profile, resume files, roadmaps and calendar events are stored in your configured
              Neon PostgreSQL database and cascade automatically if you delete your account.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
