import React, { useState } from "react";
import { ArrowRight, Sparkles } from "lucide-react";
import { useRecruiter } from "../context/RecruiterContext";

export const SignInScreen: React.FC = () => {
  const { signIn } = useRecruiter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("Recruiting Lead");
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      setError("Please enter your full name to continue.");
      return;
    }
    setError(null);
    signIn({ name, email, role });
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F7F8FA] p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm space-y-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#2E5BFF] text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-baseline gap-1">
              <span className="text-lg font-semibold tracking-tight text-slate-900">
                TalentMatch
              </span>
              <span className="text-sm font-semibold text-[#2E5BFF]">AI</span>
            </div>
            <p className="text-xs text-slate-500">
              Explainable Recruitment Intelligence Platform
            </p>
          </div>
        </div>

        <div>
          <h1 className="text-xl font-semibold text-slate-900">Sign in to workspace</h1>
          <p className="mt-1 text-xs text-slate-500">
            Your name will appear in the workspace and on recruiter interview notes and decisions.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Full name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Saranyaa M"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Work email (optional)
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@company.com"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Role
            </label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
            >
              <option>Recruiting Lead</option>
              <option>Technical Recruiter</option>
              <option>Hiring Manager</option>
              <option>Talent Partner</option>
            </select>
          </div>

          <button
            type="submit"
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#2E5BFF] px-4 py-2.5 text-xs font-medium text-white hover:bg-[#2246D8] shadow-sm"
          >
            Continue to workspace
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </form>
      </div>
    </div>
  );
};
