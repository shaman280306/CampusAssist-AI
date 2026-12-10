"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { GraduationCap, ArrowRight } from "lucide-react";
import { apiFetch, getTokens } from "@/lib/api";

export default function OnboardingPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [institution, setInstitution] = useState("");
  const [courseProgram, setCourseProgram] = useState("");
  const [department, setDepartment] = useState("");
  const [academicLevel, setAcademicLevel] = useState("");
  const [learningStyle, setLearningStyle] = useState("balanced");
  const [interests, setInterests] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const { access } = getTokens();
    if (!access) {
      router.replace("/auth?mode=signin");
      return;
    }
    apiFetch<{ profile: { full_name: string } }>("/auth/me")
      .then((me) => {
        if (me.profile?.full_name) setFullName(me.profile.full_name);
      })
      .catch(() => router.replace("/auth?mode=signin"));
  }, [router]);

  async function handleComplete(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch("/auth/me/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName,
          institution,
          course_program: courseProgram,
          department,
          academic_level: academicLevel,
          learning_style: learningStyle,
          areas_of_interest: interests
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          onboarded: true,
        }),
      });
      router.push("/workspace");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#080d19] text-[#f1f5ff] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-xl p-8 rounded-2xl bg-[#111c30] border border-blue-500/20">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#4f8cff] to-[#21d4fd] flex items-center justify-center text-[#080d19]">
            <GraduationCap className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Academic Profile Setup</h1>
            <p className="text-xs text-[#9aa9c1]">
              Personalize your private University Intelligence OS (all fields optional)
            </p>
          </div>
        </div>

        <form onSubmit={handleComplete} className="mt-6 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-[#9aa9c1] mb-1">Full Name</label>
              <input
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your name"
                className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-[#9aa9c1] mb-1">Academic Institution</label>
              <input
                value={institution}
                onChange={(e) => setInstitution(e.target.value)}
                placeholder="University / College"
                className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-[#9aa9c1] mb-1">Course / Program</label>
              <input
                value={courseProgram}
                onChange={(e) => setCourseProgram(e.target.value)}
                placeholder="e.g., B.Tech CSE"
                className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-[#9aa9c1] mb-1">Department</label>
              <input
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="e.g., Computer Science"
                className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-[#9aa9c1] mb-1">Semester / Level</label>
              <input
                value={academicLevel}
                onChange={(e) => setAcademicLevel(e.target.value)}
                placeholder="e.g., Semester 6 / Postgraduate"
                className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-[#9aa9c1] mb-1">Preferred Learning Style</label>
              <select
                value={learningStyle}
                onChange={(e) => setLearningStyle(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
              >
                <option value="balanced">Balanced Explanations &amp; Quizzes</option>
                <option value="concise">Concise Exam-Focused Notes</option>
                <option value="deep_research">Deep Research &amp; Evidence First</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs text-[#9aa9c1] mb-1">Areas of Interest (comma separated)</label>
            <input
              value={interests}
              onChange={(e) => setInterests(e.target.value)}
              placeholder="Machine Learning, Soft Computing, Distributed Systems"
              className="w-full px-3 py-2 rounded-lg bg-[#0d1526] border border-blue-500/20 text-sm text-white"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="w-full py-2.5 rounded-lg bg-[#4f8cff] hover:bg-[#3b7aed] text-white font-semibold text-sm flex items-center justify-center gap-2 transition cursor-pointer"
          >
            {saving ? "Preparing Workspace..." : "Enter CampusAssist OS"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
