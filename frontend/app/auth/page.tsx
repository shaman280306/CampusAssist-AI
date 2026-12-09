"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { GraduationCap, ArrowLeft, CheckCircle2, AlertCircle, KeyRound } from "lucide-react";
import { apiFetch, setTokens } from "@/lib/api";

type AuthMode = "signin" | "signup" | "forgot" | "reset" | "verify";

function AuthFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialMode = (searchParams.get("mode") as AuthMode) || "signin";

  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [tokenInput, setTokenInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setLoading(true);

    try {
      if (mode === "signin") {
        const res = await apiFetch<{
          access_token: string;
          refresh_token: string;
          user: { profile: { onboarded: boolean } };
        }>("/auth/signin", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        }, false);
        setTokens(res.access_token, res.refresh_token);
        router.push(res.user.profile.onboarded ? "/workspace" : "/onboarding");
      } else if (mode === "signup") {
        const res = await apiFetch<{
          access_token: string;
          refresh_token: string;
          dev_verification_token?: string;
        }>("/auth/signup", {
          method: "POST",
          body: JSON.stringify({ email, password, full_name: fullName }),
        }, false);
        setTokens(res.access_token, res.refresh_token);
        if (res.dev_verification_token) {
          setDevToken(res.dev_verification_token);
          setTokenInput(res.dev_verification_token);
          setInfo(
            "Account created! Verify your email using the development verification token below or continue to onboarding."
          );
          setMode("verify");
        } else {
          router.push("/onboarding");
        }
      } else if (mode === "verify") {
        await apiFetch("/auth/verify-email", {
          method: "POST",
          body: JSON.stringify({ token: tokenInput }),
        });
        setInfo("Email verified! Redirecting to academic onboarding...");
        setTimeout(() => router.push("/onboarding"), 800);
      } else if (mode === "forgot") {
        const res = await apiFetch<{ message: string; dev_reset_token?: string }>("/auth/forgot-password", {
          method: "POST",
          body: JSON.stringify({ email }),
        }, false);
        setInfo(res.message);
        if (res.dev_reset_token) {
          setDevToken(res.dev_reset_token);
          setTokenInput(res.dev_reset_token);
          setMode("reset");
        }
      } else if (mode === "reset") {
        await apiFetch("/auth/reset-password", {
          method: "POST",
          body: JSON.stringify({ token: tokenInput, new_password: password }),
        }, false);
        setInfo("Password updated! You can now sign in.");
        setMode("signin");
        setPassword("");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#080d19] text-[#f1f5ff] flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-md">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-xs text-[#9aa9c1] hover:text-white mb-6"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to CampusAssist AI
        </Link>

        <div className="p-8 rounded-2xl bg-[#111c30] border border-blue-500/20 shadow-2xl">
          <div className="flex items-center gap-3 mb-6">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#4f8cff] to-[#21d4fd] flex items-center justify-center text-[#080d19]">
              <GraduationCap className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">
                {mode === "signin" && "Sign In"}
                {mode === "signup" && "Create Academic Account"}
                {mode === "forgot" && "Recover Password"}
                {mode === "reset" && "Set New Password"}
                {mode === "verify" && "Verify Your Email"}
              </h1>
              <p className="text-xs text-[#9aa9c1]">CampusAssist AI — The University Intelligence OS</p>
            </div>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {info && (
            <div className="mb-4 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{info}</span>
            </div>
          )}

          {devToken && (mode === "verify" || mode === "reset") && (
            <div className="mb-4 p-3 rounded-lg bg-blue-500/10 border border-blue-400/25 text-xs">
              <div className="font-semibold text-[#21d4fd] flex items-center gap-1.5 mb-1">
                <KeyRound className="w-3.5 h-3.5" /> Local Dev Token (no SMTP configured)
              </div>
              <code className="font-mono-meta break-all text-[#f1f5ff]">{devToken}</code>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "signup" && (
              <div>
                <label className="block text-xs font-medium text-[#9aa9c1] mb-1.5">Full Name (Optional)</label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g., Ananya Sharma"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white focus:outline-none focus:border-[#4f8cff]"
                />
              </div>
            )}

            {(mode === "signin" || mode === "signup" || mode === "forgot") && (
              <div>
                <label className="block text-xs font-medium text-[#9aa9c1] mb-1.5">Academic Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="student@university.edu"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white focus:outline-none focus:border-[#4f8cff]"
                />
              </div>
            )}

            {(mode === "verify" || mode === "reset") && (
              <div>
                <label className="block text-xs font-medium text-[#9aa9c1] mb-1.5">Verification / Reset Token</label>
                <input
                  type="text"
                  required
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white font-mono-meta focus:outline-none focus:border-[#4f8cff]"
                />
              </div>
            )}

            {(mode === "signin" || mode === "signup" || mode === "reset") && (
              <div>
                <label className="block text-xs font-medium text-[#9aa9c1] mb-1.5">
                  {mode === "reset" ? "New Password (min 8 chars)" : "Password"}
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white focus:outline-none focus:border-[#4f8cff]"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg bg-[#4f8cff] hover:bg-[#3b7aed] disabled:opacity-60 text-white font-semibold text-sm transition cursor-pointer"
            >
              {loading
                ? "Processing..."
                : mode === "signin"
                ? "Sign In"
                : mode === "signup"
                ? "Create Private Account"
                : mode === "verify"
                ? "Verify Email & Continue"
                : mode === "forgot"
                ? "Request Password Recovery"
                : "Update Password"}
            </button>
          </form>

          {mode === "verify" && (
            <button
              type="button"
              onClick={() => router.push("/onboarding")}
              className="w-full mt-3 py-2 rounded-lg border border-blue-400/20 text-xs text-[#9aa9c1] hover:text-white transition"
            >
              Skip verification for now →
            </button>
          )}

          <div className="mt-6 pt-5 border-t border-blue-500/15 flex flex-wrap justify-between gap-2 text-xs text-[#9aa9c1]">
            {mode !== "signin" && (
              <button onClick={() => setMode("signin")} className="hover:text-[#21d4fd] cursor-pointer">
                Already have an account? Sign In
              </button>
            )}
            {mode !== "signup" && (
              <button onClick={() => setMode("signup")} className="hover:text-[#21d4fd] cursor-pointer">
                New user? Create account
              </button>
            )}
            {mode === "signin" && (
              <button onClick={() => setMode("forgot")} className="hover:text-[#21d4fd] cursor-pointer">
                Forgot password?
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AuthPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#080d19]" />}>
      <AuthFormContent />
    </Suspense>
  );
}
