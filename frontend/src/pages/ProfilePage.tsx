import { FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Pencil,
  Save,
  ShieldCheck,
  X,
} from "lucide-react";
import { changePassword, getMyProfile, updateMyProfile } from "../api/authApi";
import { extractApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { UserCategory } from "../types/api";
import { getUserInitials } from "../utils/userDisplay";

function validateNewPasswordPolicy(pw: string): string | null {
  if (pw.length < 8) return "Password must be at least 8 characters long.";
  if (pw.length > 128) return "Password must be at most 128 characters long.";
  if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) {
    return "Password must include at least one letter and one number.";
  }
  return null;
}

export function ProfilePage() {
  const { updateCurrentUser, clearLocalSession } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const profileQuery = useQuery({
    queryKey: ["my-profile"],
    queryFn: getMyProfile,
  });

  // Edit profile state
  const [isEditing, setIsEditing] = useState(false);
  const [name, setName] = useState("");
  const [userCategory, setUserCategory] = useState<UserCategory>("inventor");
  const [organization, setOrganization] = useState("");
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);

  // Change password state (strictly kept in component memory, never localStorage/logs)
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showCurrentPw, setShowCurrentPw] = useState(false);
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (profileQuery.data && !isEditing) {
      setName(profileQuery.data.name);
      setUserCategory(
        (profileQuery.data.user_category as UserCategory) || "inventor"
      );
      setOrganization(profileQuery.data.organization ?? "");
    }
  }, [profileQuery.data, isEditing]);

  const updateMutation = useMutation({
    mutationFn: () =>
      updateMyProfile({
        name: name.trim(),
        user_category: userCategory,
        organization: organization.trim(),
      }),
    onSuccess: (updated) => {
      setProfileError(null);
      setProfileSuccess("Profile updated successfully.");
      setIsEditing(false);
      updateCurrentUser(updated);
      queryClient.setQueryData(["my-profile"], updated);
    },
    onError: (err) => {
      setProfileSuccess(null);
      setProfileError(extractApiErrorMessage(err, "Unable to update profile."));
    },
  });

  const passwordMutation = useMutation({
    mutationFn: () =>
      changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    onSuccess: (res) => {
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPasswordError(null);
      setPasswordSuccess(
        `${res.message} Active refresh sessions were revoked for security. Redirecting to Sign In...`
      );
      clearLocalSession();
      navigate("/login", {
        replace: true,
        state: {
          notice:
            "Password changed successfully and active sessions were revoked. Please sign in with your new password.",
        },
      });
    },
    onError: (err) => {
      setPasswordSuccess(null);
      setPasswordError(extractApiErrorMessage(err, "Unable to change password."));
    },
  });

  const handleProfileSave = (e: FormEvent) => {
    e.preventDefault();
    setProfileError(null);
    setProfileSuccess(null);
    if (name.trim().length < 2) {
      setProfileError("Name must be at least 2 characters.");
      return;
    }
    updateMutation.mutate();
  };

  const handleCancelEdit = () => {
    if (profileQuery.data) {
      setName(profileQuery.data.name);
      setUserCategory(
        (profileQuery.data.user_category as UserCategory) || "inventor"
      );
      setOrganization(profileQuery.data.organization ?? "");
    }
    setProfileError(null);
    setIsEditing(false);
  };

  const handlePasswordSubmit = (e: FormEvent) => {
    e.preventDefault();
    setPasswordError(null);
    setPasswordSuccess(null);

    if (!currentPassword) {
      setPasswordError("Current password is required.");
      return;
    }
    const policyErr = validateNewPasswordPolicy(newPassword);
    if (policyErr) {
      setPasswordError(policyErr);
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("New password and confirmation do not match.");
      return;
    }
    passwordMutation.mutate();
  };

  if (profileQuery.isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#A3A3A3]">
        <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
        Loading your account profile...
      </div>
    );
  }

  if (profileQuery.isError || !profileQuery.data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <div
          role="alert"
          className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-5 text-sm text-rose-200"
        >
          {extractApiErrorMessage(profileQuery.error, "Failed to load profile.")}
        </div>
      </div>
    );
  }

  const profile = profileQuery.data;

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">Account Profile &amp; Security</h1>
        <p className="mt-1 text-sm text-[#A3A3A3]">
          View your account details, update profile preferences, and manage your password securely.
        </p>
      </div>

      {/* Profile Details & Edit Card */}
      <section className="rounded-2xl border border-[#242424] bg-[#121212] p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#202020] pb-4">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[#2D2D2D] bg-[#191919] text-sm font-semibold text-[#F5F5F5]">
              {getUserInitials(profile)}
            </span>
            <div>
              <h2 className="text-lg font-semibold text-[#F5F5F5]">Profile Details</h2>
              <p className="text-xs capitalize text-[#858585]">
                {profile.user_category} research account
              </p>
            </div>
          </div>

          {!isEditing && (
            <button
              type="button"
              onClick={() => {
                setProfileSuccess(null);
                setProfileError(null);
                setIsEditing(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-[#202020]"
            >
              <Pencil className="h-3.5 w-3.5" />
              Edit Profile
            </button>
          )}
        </div>

        {profileSuccess && (
          <div
            role="status"
            className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-200"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>{profileSuccess}</span>
          </div>
        )}

        {profileError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {profileError}
          </div>
        )}

        {!isEditing ? (
          <dl className="mt-5 grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
              <dt className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                Full Name
              </dt>
              <dd className="mt-1 text-sm font-medium text-[#F5F5F5]">{profile.name}</dd>
            </div>

            <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
              <dt className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                Email Address (Read-Only)
              </dt>
              <dd className="mt-1 text-sm font-medium text-[#F5F5F5]">{profile.email}</dd>
            </div>

            <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
              <dt className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                User Category
              </dt>
              <dd className="mt-1 text-sm font-medium capitalize text-[#F5F5F5]">
                {profile.user_category}
              </dd>
            </div>

            <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
              <dt className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                Organization / University
              </dt>
              <dd className="mt-1 text-sm font-medium text-[#F5F5F5]">
                {profile.organization || "Not specified"}
              </dd>
            </div>

            <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
              <dt className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                Account Role
              </dt>
              <dd className="mt-1 inline-flex items-center gap-1.5 text-sm font-medium uppercase text-[#F5F5F5]">
                <ShieldCheck className="h-4 w-4 text-[#C9A66B]" />
                {profile.role}
              </dd>
            </div>

            <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
              <dt className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                Account Status &amp; Created
              </dt>
              <dd className="mt-1 flex flex-wrap items-center gap-2 text-sm text-[#F5F5F5]">
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    profile.is_active
                      ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border border-rose-500/30 bg-rose-500/10 text-rose-300"
                  }`}
                >
                  {profile.is_active ? "Active" : "Inactive"}
                </span>
                <span className="text-xs text-[#737373]">
                  Joined {new Date(profile.created_at).toLocaleDateString()}
                </span>
              </dd>
            </div>
          </dl>
        ) : (
          <form onSubmit={handleProfileSave} className="mt-5 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="profile-name" className="block text-sm font-medium text-[#D4D4D4]">
                  Full Name
                </label>
                <input
                  id="profile-name"
                  type="text"
                  required
                  minLength={2}
                  maxLength={120}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="profile-email" className="block text-sm font-medium text-[#D4D4D4]">
                  Email Address (Read-Only)
                </label>
                <input
                  id="profile-email"
                  type="email"
                  disabled
                  value={profile.email}
                  className="mt-1 w-full cursor-not-allowed rounded-xl border border-[#242424] bg-[#0D0D0D] px-3 py-2 text-sm text-[#737373]"
                />
              </div>

              <div>
                <label
                  htmlFor="profile-category"
                  className="block text-sm font-medium text-[#D4D4D4]"
                >
                  User Category
                </label>
                <select
                  id="profile-category"
                  value={userCategory}
                  onChange={(e) => setUserCategory(e.target.value as UserCategory)}
                  className="mt-1 w-full rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
                >
                  <option value="inventor">Inventor</option>
                  <option value="student">Student</option>
                  <option value="researcher">Researcher</option>
                  <option value="startup">Startup</option>
                </select>
              </div>

              <div>
                <label htmlFor="profile-org" className="block text-sm font-medium text-[#D4D4D4]">
                  Organization / University
                </label>
                <input
                  id="profile-org"
                  type="text"
                  maxLength={160}
                  value={organization}
                  onChange={(e) => setOrganization(e.target.value)}
                  placeholder="Optional affiliation"
                  className="mt-1 w-full rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-2">
              <button
                type="submit"
                disabled={updateMutation.isPending}
                className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
              >
                {updateMutation.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Save className="h-4 w-4" />
                )}
                Save Changes
              </button>
              <button
                type="button"
                disabled={updateMutation.isPending}
                onClick={handleCancelEdit}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-4 py-2 text-sm font-medium text-[#D4D4D4] hover:bg-[#202020]"
              >
                <X className="h-4 w-4" />
                Cancel
              </button>
            </div>
          </form>
        )}
      </section>

      {/* Change Password Card */}
      <section className="rounded-2xl border border-[#292929] bg-[#111111] p-6">
        <div className="flex items-center gap-2.5 border-b border-[#242424] pb-4">
          <KeyRound className="h-5 w-5 text-[#C9A66B]" />
          <div>
            <h2 className="text-lg font-semibold text-[#F5F5F5]">Change Password</h2>
            <p className="text-xs text-[#737373]">
              Updating your password revokes active refresh-token sessions and requires signing in
              again.
            </p>
          </div>
        </div>

        {passwordSuccess && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-200">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>{passwordSuccess}</span>
          </div>
        )}

        {passwordError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {passwordError}
          </div>
        )}

        <form onSubmit={handlePasswordSubmit} className="mt-5 max-w-lg space-y-4">
          <div>
            <label htmlFor="pw-current" className="block text-sm font-medium text-[#D4D4D4]">
              Current Password
            </label>
            <div className="relative mt-1">
              <input
                id="pw-current"
                type={showCurrentPw ? "text" : "password"}
                required
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#191919] py-2 pl-3 pr-10 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
              />
              <button
                type="button"
                aria-label={showCurrentPw ? "Hide current password" : "Show current password"}
                onClick={() => setShowCurrentPw((v) => !v)}
                className="absolute right-2.5 top-2.5 text-[#737373] hover:text-[#F5F5F5]"
              >
                {showCurrentPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="pw-new" className="block text-sm font-medium text-[#D4D4D4]">
              New Password
            </label>
            <div className="relative mt-1">
              <input
                id="pw-new"
                type={showNewPw ? "text" : "password"}
                required
                minLength={8}
                maxLength={128}
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#191919] py-2 pl-3 pr-10 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
              />
              <button
                type="button"
                aria-label={showNewPw ? "Hide new password" : "Show new password"}
                onClick={() => setShowNewPw((v) => !v)}
                className="absolute right-2.5 top-2.5 text-[#737373] hover:text-[#F5F5F5]"
              >
                {showNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <p className="mt-1 text-xs text-[#737373]">
              8–128 characters with at least one letter and one number.
            </p>
          </div>

          <div>
            <label htmlFor="pw-confirm" className="block text-sm font-medium text-[#D4D4D4]">
              Confirm New Password
            </label>
            <div className="relative mt-1">
              <input
                id="pw-confirm"
                type={showConfirmPw ? "text" : "password"}
                required
                minLength={8}
                maxLength={128}
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-xl border border-[#292929] bg-[#191919] py-2 pl-3 pr-10 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
              />
              <button
                type="button"
                aria-label={showConfirmPw ? "Hide confirm password" : "Show confirm password"}
                onClick={() => setShowConfirmPw((v) => !v)}
                className="absolute right-2.5 top-2.5 text-[#737373] hover:text-[#F5F5F5]"
              >
                {showConfirmPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={passwordMutation.isPending}
            className="ipr-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-50"
          >
            {passwordMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Update Password
          </button>
        </form>
      </section>
    </div>
  );
}
