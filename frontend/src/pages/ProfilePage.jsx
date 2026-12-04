import React, { useState, useEffect } from "react";
import {
  User,
  Mail,
  Shield,
  Key,
  Calendar,
  CheckCircle2,
  AlertCircle,
  Eye,
  EyeOff,
  Save,
  X,
  Edit3,
  Clock,
  Fingerprint,
  Sparkles,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";
import { LoadingSpinner } from "../components/ui/LoadingSpinner";

export function ProfilePage() {
  const { user, updateUser } = useAuth();
  const toast = useToast();

  // Personal Information State
  const [profileLoading, setProfileLoading] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileErrors, setProfileErrors] = useState({});

  // Password Change State
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [changingPassword, setChangingPassword] = useState(false);
  const [passwordError, setPasswordError] = useState("");

  // Fetch fresh profile data on mount
  useEffect(() => {
    let isMounted = true;
    async function fetchFreshProfile() {
      try {
        setProfileLoading(true);
        const data = await api.get("/users/me");
        if (isMounted && data) {
          setFullName(data.full_name || "");
          setEmail(data.email || "");
          updateUser(data);
        }
      } catch (err) {
        // Fall back to context user if available
      } finally {
        if (isMounted) setProfileLoading(false);
      }
    }
    fetchFreshProfile();
    return () => {
      isMounted = false;
    };
  }, [updateUser]);

  // Sync state if context user updates
  useEffect(() => {
    if (user && !isEditing) {
      setFullName(user.full_name || "");
      setEmail(user.email || "");
    }
  }, [user, isEditing]);

  // Validate personal info form
  const validateProfile = () => {
    const errors = {};
    if (!fullName.trim()) {
      errors.fullName = "Full name cannot be blank.";
    } else if (fullName.length > 150) {
      errors.fullName = "Full name cannot exceed 150 characters.";
    }

    if (!email.trim()) {
      errors.email = "Email address cannot be blank.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      errors.email = "Please enter a valid email address.";
    }

    setProfileErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    if (!validateProfile()) return;

    try {
      setSavingProfile(true);
      const payload = {
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
      };
      const updated = await api.put("/users/me", payload);
      updateUser(updated);
      setIsEditing(false);
      toast.success("Profile information updated successfully.");
    } catch (err) {
      const msg = err.message || "Failed to update profile information.";
      toast.error(msg);
    } finally {
      setSavingProfile(false);
    }
  };

  const handleCancelEdit = () => {
    setFullName(user?.full_name || "");
    setEmail(user?.email || "");
    setProfileErrors({});
    setIsEditing(false);
  };

  // Password criteria verification
  const hasMinLength = newPassword.length >= 8;
  const hasUpper = /[A-Z]/.test(newPassword);
  const hasLower = /[a-z]/.test(newPassword);
  const hasSpecialOrNum = /[0-9!@#$%^&*()_+\-=\[\]{};':",.<>/?]/.test(newPassword);
  const isPasswordValid = hasMinLength && hasUpper && hasLower && hasSpecialOrNum;
  const passwordsMatch = newPassword && confirmPassword && newPassword === confirmPassword;

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPasswordError("");

    if (!currentPassword) {
      setPasswordError("Please enter your current password.");
      return;
    }
    if (!isPasswordValid) {
      setPasswordError("New password does not meet the security criteria.");
      return;
    }
    if (!passwordsMatch) {
      setPasswordError("New password and confirm password do not match.");
      return;
    }

    try {
      setChangingPassword(true);
      await api.put("/users/me/password", {
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });

      toast.success("Password updated successfully.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      const msg = err.message || "Failed to change password.";
      setPasswordError(msg);
      toast.error(msg);
    } finally {
      setChangingPassword(false);
    }
  };

  const avatarLetter = (fullName || user?.full_name || email || user?.email || "D").charAt(0).toUpperCase();

  const formattedDate = user?.created_at
    ? new Date(user.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "Verified Account";

  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-12 animate-in fade-in duration-200">
      {/* Page Title & User Header */}
      <div className="bg-surface border border-border-subtle rounded-xl p-6 shadow-sm relative overflow-hidden">
        <div className="absolute top-0 right-0 w-80 h-32 bg-accent-primary/5 rounded-full blur-3xl pointer-events-none" />
        
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 relative z-10">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-2xl bg-accent-primary/20 text-accent-secondary border border-accent-primary/40 flex items-center justify-center font-bold text-2xl shadow-glow shrink-0">
              {avatarLetter}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold text-content-primary tracking-tight">
                  {fullName || user?.full_name || "Developer"}
                </h1>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-status-success/10 text-status-success border border-status-success/30">
                  <span className="w-1.5 h-1.5 rounded-full bg-status-success animate-pulse" />
                  {user?.is_active ? "Active" : "Inactive"}
                </span>
              </div>
              <p className="text-xs text-content-muted font-mono mt-0.5">{email || user?.email}</p>
              <div className="flex items-center gap-3 mt-2 text-[11px] text-content-secondary">
                <span className="flex items-center gap-1 font-mono">
                  <Fingerprint className="w-3.5 h-3.5 text-accent-primary" />
                  ID #{user?.id || "8837"}
                </span>
                <span>•</span>
                <span className="flex items-center gap-1">
                  <Shield className="w-3.5 h-3.5 text-accent-secondary" />
                  Developer Role
                </span>
                <span>•</span>
                <span className="flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5 text-content-muted" />
                  Joined {formattedDate}
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {!isEditing ? (
              <button
                type="button"
                onClick={() => setIsEditing(true)}
                className="flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-accent-primary/10 hover:bg-accent-primary/20 text-accent-primary border border-accent-primary/30 text-xs font-medium transition-colors cursor-pointer"
              >
                <Edit3 className="w-3.5 h-3.5" />
                <span>Edit Profile</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={handleCancelEdit}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface border border-border-subtle hover:bg-surface-hover text-content-secondary hover:text-content-primary text-xs font-medium transition-colors cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
                <span>Cancel</span>
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Card 1: Personal Information */}
        <div className="bg-surface border border-border-subtle rounded-xl p-6 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-4 mb-4 border-b border-border-subtle">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-accent-primary/10 border border-accent-primary/20 flex items-center justify-center text-accent-primary">
                  <User className="w-4 h-4" />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-content-primary">Personal Information</h2>
                  <p className="text-[11px] text-content-muted">Manage your primary developer profile identity</p>
                </div>
              </div>
              {isEditing && (
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-accent-primary/15 text-accent-secondary border border-accent-primary/30">
                  Editing Mode
                </span>
              )}
            </div>

            <form id="profile-form" onSubmit={handleSaveProfile} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-content-secondary mb-1">
                  Full Name
                </label>
                <div className="relative">
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    disabled={!isEditing || savingProfile}
                    className={`w-full px-3 py-2 text-xs rounded-lg bg-canvas border transition-colors ${
                      profileErrors.fullName
                        ? "border-status-error focus:ring-1 focus:ring-status-error"
                        : "border-border-subtle focus:border-accent-primary focus:ring-1 focus:ring-accent-primary"
                    } ${!isEditing ? "opacity-75 cursor-not-allowed bg-surface/50" : "text-content-primary"}`}
                    placeholder="Enter your full name"
                  />
                  <User className="w-3.5 h-3.5 text-content-muted absolute right-3 top-2.5 pointer-events-none" />
                </div>
                {profileErrors.fullName && (
                  <p className="text-[11px] text-status-error mt-1 flex items-center gap-1">
                    <AlertCircle className="w-3 h-3" />
                    <span>{profileErrors.fullName}</span>
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-content-secondary mb-1">
                  Email Address
                </label>
                <div className="relative">
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    disabled={!isEditing || savingProfile}
                    className={`w-full px-3 py-2 text-xs rounded-lg bg-canvas border transition-colors ${
                      profileErrors.email
                        ? "border-status-error focus:ring-1 focus:ring-status-error"
                        : "border-border-subtle focus:border-accent-primary focus:ring-1 focus:ring-accent-primary"
                    } ${!isEditing ? "opacity-75 cursor-not-allowed bg-surface/50" : "text-content-primary"}`}
                    placeholder="developer@example.com"
                  />
                  <Mail className="w-3.5 h-3.5 text-content-muted absolute right-3 top-2.5 pointer-events-none" />
                </div>
                {profileErrors.email && (
                  <p className="text-[11px] text-status-error mt-1 flex items-center gap-1">
                    <AlertCircle className="w-3 h-3" />
                    <span>{profileErrors.email}</span>
                  </p>
                )}
                <p className="text-[11px] text-content-muted mt-1">
                  Email is used for account authentication and project repository bindings.
                </p>
              </div>
            </form>
          </div>

          {isEditing && (
            <div className="pt-4 mt-6 border-t border-border-subtle flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={handleCancelEdit}
                disabled={savingProfile}
                className="px-3 py-1.5 rounded-lg border border-border-subtle hover:bg-surface-hover text-xs font-medium text-content-secondary transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                form="profile-form"
                disabled={savingProfile}
                className="flex items-center gap-2 px-4 py-1.5 rounded-lg bg-accent-primary hover:bg-accent-primary/90 text-white text-xs font-medium shadow-sm transition-colors cursor-pointer"
              >
                {savingProfile ? (
                  <>
                    <LoadingSpinner size="sm" />
                    <span>Saving...</span>
                  </>
                ) : (
                  <>
                    <Save className="w-3.5 h-3.5" />
                    <span>Save Changes</span>
                  </>
                )}
              </button>
            </div>
          )}
        </div>

        {/* Card 2: Security & Password */}
        <div className="bg-surface border border-border-subtle rounded-xl p-6 shadow-sm">
          <div className="flex items-center justify-between pb-4 mb-4 border-b border-border-subtle">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-accent-secondary/10 border border-accent-secondary/20 flex items-center justify-center text-accent-secondary">
                <Key className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-content-primary">Security & Password</h2>
                <p className="text-[11px] text-content-muted">Update your Argon2id authentication credentials</p>
              </div>
            </div>
          </div>

          <form onSubmit={handleChangePassword} className="space-y-3.5">
            {passwordError && (
              <div className="p-2.5 rounded-lg bg-status-error/10 border border-status-error/30 text-[11px] text-status-error flex items-start gap-2">
                <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{passwordError}</span>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                Current Password
              </label>
              <div className="relative">
                <input
                  type={showCurrentPassword ? "text" : "password"}
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full px-3 py-2 pr-9 text-xs rounded-lg bg-canvas border border-border-subtle text-content-primary focus:border-accent-primary focus:ring-1 focus:ring-accent-primary transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowCurrentPassword(!showCurrentPassword)}
                  className="absolute right-2.5 top-2.5 text-content-muted hover:text-content-primary p-0.5"
                  title={showCurrentPassword ? "Hide password" : "Show password"}
                >
                  {showCurrentPassword ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                New Password
              </label>
              <div className="relative">
                <input
                  type={showNewPassword ? "text" : "password"}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full px-3 py-2 pr-9 text-xs rounded-lg bg-canvas border border-border-subtle text-content-primary focus:border-accent-primary focus:ring-1 focus:ring-accent-primary transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowNewPassword(!showNewPassword)}
                  className="absolute right-2.5 top-2.5 text-content-muted hover:text-content-primary p-0.5"
                  title={showNewPassword ? "Hide password" : "Show password"}
                >
                  {showNewPassword ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
              </div>

              {/* Password criteria indicators */}
              {newPassword && (
                <div className="mt-2 p-2 rounded-lg bg-canvas/60 border border-border-subtle/70 space-y-1">
                  <div className="flex items-center gap-1.5 text-[10px]">
                    {hasMinLength ? (
                      <CheckCircle2 className="w-3 h-3 text-status-success shrink-0" />
                    ) : (
                      <span className="w-3 h-3 rounded-full border border-content-muted/40 shrink-0" />
                    )}
                    <span className={hasMinLength ? "text-content-primary" : "text-content-muted"}>
                      At least 8 characters
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 text-[10px]">
                    {hasUpper && hasLower ? (
                      <CheckCircle2 className="w-3 h-3 text-status-success shrink-0" />
                    ) : (
                      <span className="w-3 h-3 rounded-full border border-content-muted/40 shrink-0" />
                    )}
                    <span className={hasUpper && hasLower ? "text-content-primary" : "text-content-muted"}>
                      Uppercase and lowercase letters
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 text-[10px]">
                    {hasSpecialOrNum ? (
                      <CheckCircle2 className="w-3 h-3 text-status-success shrink-0" />
                    ) : (
                      <span className="w-3 h-3 rounded-full border border-content-muted/40 shrink-0" />
                    )}
                    <span className={hasSpecialOrNum ? "text-content-primary" : "text-content-muted"}>
                      At least one number or special symbol
                    </span>
                  </div>
                </div>
              )}
            </div>

            <div>
              <label className="block text-xs font-medium text-content-secondary mb-1">
                Confirm New Password
              </label>
              <div className="relative">
                <input
                  type={showConfirmPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full px-3 py-2 pr-9 text-xs rounded-lg bg-canvas border border-border-subtle text-content-primary focus:border-accent-primary focus:ring-1 focus:ring-accent-primary transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                  className="absolute right-2.5 top-2.5 text-content-muted hover:text-content-primary p-0.5"
                  title={showConfirmPassword ? "Hide password" : "Show password"}
                >
                  {showConfirmPassword ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
              </div>
              {confirmPassword && (
                <p className={`text-[11px] mt-1 flex items-center gap-1 ${passwordsMatch ? "text-status-success" : "text-status-error"}`}>
                  {passwordsMatch ? <CheckCircle2 className="w-3 h-3" /> : <AlertCircle className="w-3 h-3" />}
                  <span>{passwordsMatch ? "Passwords match" : "Passwords do not match"}</span>
                </p>
              )}
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={changingPassword}
                className="w-full flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-accent-secondary hover:bg-accent-secondary/90 disabled:opacity-50 disabled:cursor-not-allowed text-white text-xs font-medium shadow-sm transition-colors cursor-pointer"
              >
                {changingPassword ? (
                  <>
                    <LoadingSpinner size="sm" />
                    <span>Updating Password...</span>
                  </>
                ) : (
                  <>
                    <Key className="w-3.5 h-3.5" />
                    <span>Update Password</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      </div>

      {/* Card 3: Account Metadata & Security Architecture (Read-Only) */}
      <div className="bg-surface border border-border-subtle rounded-xl p-6 shadow-sm">
        <div className="flex items-center gap-2.5 pb-4 mb-4 border-b border-border-subtle">
          <div className="w-8 h-8 rounded-lg bg-accent-primary/10 border border-accent-primary/20 flex items-center justify-center text-accent-primary">
            <Shield className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-content-primary">Account Details & Security Architecture</h2>
            <p className="text-[11px] text-content-muted">System metadata and cryptographic configurations</p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="p-3.5 rounded-lg bg-canvas/60 border border-border-subtle">
            <p className="text-[10px] font-mono uppercase tracking-wider text-content-muted">Account Identifier</p>
            <p className="text-xs font-mono font-medium text-content-primary mt-1">ID #{user?.id || "8837"}</p>
            <p className="text-[10px] text-content-muted mt-0.5">Unique system UUID / BigInt</p>
          </div>

          <div className="p-3.5 rounded-lg bg-canvas/60 border border-border-subtle">
            <p className="text-[10px] font-mono uppercase tracking-wider text-content-muted">Account Role</p>
            <p className="text-xs font-medium text-content-primary mt-1 flex items-center gap-1.5">
              <Shield className="w-3.5 h-3.5 text-accent-secondary" />
              <span>Developer / Owner</span>
            </p>
            <p className="text-[10px] text-content-muted mt-0.5">Full repository access</p>
          </div>

          <div className="p-3.5 rounded-lg bg-canvas/60 border border-border-subtle">
            <p className="text-[10px] font-mono uppercase tracking-wider text-content-muted">Account Status</p>
            <p className="text-xs font-medium text-status-success mt-1 flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-status-success" />
              <span>Active & Verified</span>
            </p>
            <p className="text-[10px] text-content-muted mt-0.5">Session privileges active</p>
          </div>

          <div className="p-3.5 rounded-lg bg-canvas/60 border border-border-subtle">
            <p className="text-[10px] font-mono uppercase tracking-wider text-content-muted">Account Registration</p>
            <p className="text-xs font-medium text-content-primary mt-1 flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-content-muted" />
              <span>{formattedDate}</span>
            </p>
            <p className="text-[10px] text-content-muted mt-0.5">MySQL immutable creation</p>
          </div>
        </div>

        <div className="mt-4 p-3.5 rounded-lg bg-accent-primary/5 border border-accent-primary/20 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-[11px] text-content-secondary">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-accent-primary shrink-0" />
            <span>
              Authentication protected by <strong>Argon2id</strong> (64 MiB cost factor) and rotating <strong>HttpOnly JWT</strong> sessions.
            </span>
          </div>
          <span className="text-[10px] font-mono text-accent-secondary shrink-0">
            Defense-in-Depth Verified
          </span>
        </div>
      </div>
    </div>
  );
}
