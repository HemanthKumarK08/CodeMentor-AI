import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Terminal, Lock, Mail, User, Eye, EyeOff, Check, X, ArrowRight } from "lucide-react";
import { Input } from "../components/ui/Input";
import { Button } from "../components/ui/Button";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [formError, setFormError] = useState("");

  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  // Password requirement checks
  const checks = {
    length: password.length >= 8,
    upper: /[A-Z]/.test(password),
    lower: /[a-z]/.test(password),
    specialOrDigit: /[0-9!@#$%^&*()_+\-=\[\]{};':",.<>/?]/.test(password),
    match: password.length > 0 && password === confirmPassword,
  };

  const isPasswordValid = checks.length && checks.upper && checks.lower && checks.specialOrDigit;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError("");

    if (!email.trim() || !password || !confirmPassword) {
      setFormError("Please fill in all required fields.");
      return;
    }

    if (!isPasswordValid) {
      setFormError("Please ensure your password satisfies all security criteria.");
      return;
    }

    if (password !== confirmPassword) {
      setFormError("Passwords do not match.");
      return;
    }

    setIsLoading(true);
    try {
      await register({
        email: email.trim(),
        password,
        full_name: fullName.trim() || undefined,
      });
      toast.success("Account created successfully! Welcome to CodeMentor AI.");
      navigate("/dashboard");
    } catch (err) {
      setFormError(err.message || "Registration failed. Please try again.");
      toast.error(err.message || "Registration failed");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-canvas flex flex-col justify-center items-center p-4 relative overflow-hidden py-10">
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-accent-primary/10 rounded-full blur-3xl pointer-events-none" />

      <div className="w-full max-w-md z-10">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-accent-primary/10 border border-accent-primary/30 text-accent-primary shadow-glow mb-4">
            <Terminal className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold text-content-primary tracking-tight">
            Create Developer Account
          </h1>
          <p className="text-xs text-content-secondary mt-1.5">
            Start reverse-engineering and understanding codebases with AI
          </p>
        </div>

        <div className="bg-surface border border-border-subtle rounded-xl p-6 sm:p-8 shadow-card">
          {formError && (
            <div className="mb-5 p-3 rounded-md bg-status-error/10 border border-status-error/30 text-status-error text-xs flex items-center gap-2">
              <span>{formError}</span>
            </div>
          )}

          <form noValidate onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Full Name (Optional)"
              type="text"
              autoComplete="name"
              placeholder="Alex Mercer"
              leftIcon={User}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              disabled={isLoading}
            />

            <Input
              label="Email Address"
              type="email"
              autoComplete="email"
              placeholder="developer@example.com"
              leftIcon={Mail}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={isLoading}
              required
            />

            <Input
              label="Password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="••••••••"
              leftIcon={Lock}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={isLoading}
              required
              rightElement={
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="hover:text-content-primary transition-colors focus:outline-none"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              }
            />

            <Input
              label="Confirm Password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="••••••••"
              leftIcon={Lock}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              disabled={isLoading}
              required
            />

            {/* Password Validation Checklist */}
            <div className="p-3 bg-canvas/60 border border-border-subtle rounded-md space-y-1.5 text-[11px]">
              <p className="text-content-secondary font-medium mb-1">Security Requirements:</p>
              <div className="grid grid-cols-2 gap-1.5">
                <div className={`flex items-center gap-1.5 ${checks.length ? "text-status-success" : "text-content-muted"}`}>
                  {checks.length ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                  <span>8+ characters</span>
                </div>
                <div className={`flex items-center gap-1.5 ${checks.upper ? "text-status-success" : "text-content-muted"}`}>
                  {checks.upper ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                  <span>1 uppercase letter</span>
                </div>
                <div className={`flex items-center gap-1.5 ${checks.lower ? "text-status-success" : "text-content-muted"}`}>
                  {checks.lower ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                  <span>1 lowercase letter</span>
                </div>
                <div className={`flex items-center gap-1.5 ${checks.specialOrDigit ? "text-status-success" : "text-content-muted"}`}>
                  {checks.specialOrDigit ? <Check className="w-3.5 h-3.5" /> : <X className="w-3.5 h-3.5" />}
                  <span>1 number or symbol</span>
                </div>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="w-full mt-2"
              isLoading={isLoading}
              rightIcon={ArrowRight}
            >
              Create Account
            </Button>
          </form>

          <div className="mt-6 pt-5 border-t border-border-subtle text-center">
            <p className="text-xs text-content-secondary">
              Already have an account?{" "}
              <Link
                to="/login"
                className="text-accent-secondary hover:underline font-medium ml-1"
              >
                Sign In
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
