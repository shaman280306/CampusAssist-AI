"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  GraduationCap,
  ShieldCheck,
  Sparkles,
  BookOpen,
  GitBranch,
  CalendarClock,
  Microscope,
  ArrowRight,
  Lock,
  Layers,
} from "lucide-react";
import { getTokens } from "@/lib/api";

export default function LandingPage() {
  const [hasSession, setHasSession] = useState(false);

  useEffect(() => {
    const id = setTimeout(() => {
      const { access } = getTokens();
      setHasSession(Boolean(access));
    }, 0);
    return () => clearTimeout(id);
  }, []);

  const pillars = [
    {
      icon: Sparkles,
      title: "Evidence Intelligence Layer",
      desc: "Every AI response is categorized as Document Verified, General Academic Guidance, or Insufficient Document Evidence with page-level excerpts.",
    },
    {
      icon: BookOpen,
      title: "CampusMind Semantic Discovery",
      desc: "Natural-language vector retrieval across your private workspace documents using dense sentence embeddings and cross-encoder reranking.",
    },
    {
      icon: Layers,
      title: "StudyForge Learning Studio",
      desc: "Generate structured revision notes, interactive practice quizzes with real scoring, flashcards, and viva preparation guides.",
    },
    {
      icon: Microscope,
      title: "ResearchPilot Multi-Doc Analysis",
      desc: "Compare multiple papers or regulations side-by-side to extract methodologies, findings, limitations, and evidence matrices.",
    },
    {
      icon: CalendarClock,
      title: "Academic Radar & Timeline",
      desc: "Extract deadlines and examination dates from circulars, verify them in a review workflow, and export to standard .ics calendars.",
    },
    {
      icon: GitBranch,
      title: "Knowledge Graph & Lineage",
      desc: "Visualize concept relationships and trace generated answers back to their exact source documents, pages, and excerpts.",
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#080d19] text-[#f1f5ff]">
      <header className="border-b border-blue-500/15 bg-[#0d1526]/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#4f8cff] to-[#21d4fd] flex items-center justify-center text-[#080d19] shadow-lg shadow-blue-500/20">
              <GraduationCap className="w-6 h-6" />
            </div>
            <div>
              <div className="font-bold text-lg tracking-tight">CampusAssist AI</div>
              <div className="text-[11px] uppercase tracking-widest text-[#21d4fd] font-semibold">
                The University Intelligence OS
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {hasSession ? (
              <Link
                href="/workspace"
                className="px-4 py-2 rounded-lg bg-[#4f8cff] hover:bg-[#3b7aed] text-white text-sm font-semibold flex items-center gap-2 transition"
              >
                Open Workspace <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link
                  href="/auth?mode=signin"
                  className="px-4 py-2 rounded-lg border border-blue-400/25 hover:border-blue-400/50 text-sm font-medium text-[#f1f5ff] transition"
                >
                  Sign In
                </Link>
                <Link
                  href="/auth?mode=signup"
                  className="px-4 py-2 rounded-lg bg-[#4f8cff] hover:bg-[#3b7aed] text-white text-sm font-semibold flex items-center gap-2 transition"
                >
                  Create Account <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="max-w-7xl mx-auto px-6 pt-16 pb-14">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-400/25 text-[#21d4fd] text-xs font-semibold uppercase tracking-wider mb-6">
              <Lock className="w-3.5 h-3.5" /> Multi-User Isolated Academic Intelligence
            </div>
            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-[1.12] text-white">
              One Intelligence.{" "}
              <span className="bg-gradient-to-r from-[#4f8cff] to-[#21d4fd] bg-clip-text text-transparent">
                Every Academic Possibility.
              </span>
            </h1>
            <p className="mt-5 text-lg text-[#9aa9c1] leading-relaxed">
              Your documents. Your intelligence. Your private academic workspace. Upload syllabi,
              regulations, research papers, and study materials into an evidence-grounded AI operating
              system built for students, researchers, and faculty.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <Link
                href={hasSession ? "/workspace" : "/auth?mode=signup"}
                className="px-6 py-3 rounded-xl bg-gradient-to-r from-[#4f8cff] to-[#2563eb] hover:opacity-95 text-white font-semibold flex items-center gap-2 shadow-lg shadow-blue-600/25 transition"
              >
                {hasSession ? "Enter Academic Workspace" : "Launch Private Workspace"}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/auth?mode=signin"
                className="px-6 py-3 rounded-xl bg-[#111c30] border border-blue-400/20 hover:border-blue-400/45 text-[#f1f5ff] font-semibold transition"
              >
                Sign In to Existing Account
              </Link>
            </div>
          </div>

          {/* Trust Banner */}
          <div className="mt-12 p-5 rounded-2xl bg-[#111c30] border border-blue-500/15 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <ShieldCheck className="w-6 h-6 text-emerald-400 shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold text-sm text-white">
                  Strict Tenant Isolation & Transparent Evidence Boundaries
                </div>
                <p className="text-xs text-[#9aa9c1] mt-1">
                  Uploaded documents, vector embeddings, conversations, and study assets are strictly
                  scoped to your authenticated account and workspace. Document excerpts sent for AI
                  inference are explicitly fenced against prompt injection.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Pillars Grid */}
        <section className="max-w-7xl mx-auto px-6 pb-20">
          <h2 className="text-2xl font-bold text-white mb-6">Core Platform Capabilities</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {pillars.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="p-6 rounded-2xl bg-[#111c30] border border-blue-500/15 hover:border-[#4f8cff]/45 transition"
                >
                  <div className="w-10 h-10 rounded-lg bg-[#17243a] border border-blue-400/20 flex items-center justify-center text-[#21d4fd] mb-4">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="font-bold text-base text-white">{item.title}</h3>
                  <p className="mt-2 text-sm text-[#9aa9c1] leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      <footer className="border-t border-blue-500/15 py-6 px-6 text-center text-xs text-[#9aa9c1]">
        CampusAssist AI — The University Intelligence OS. Powered by FastAPI, Next.js, ChromaDB &amp; Groq.
      </footer>
    </div>
  );
}
