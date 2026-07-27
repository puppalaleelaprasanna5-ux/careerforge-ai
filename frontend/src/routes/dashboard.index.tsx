import { createFileRoute, Link } from "@tanstack/react-router";
import { motion } from "framer-motion";
import {
  FileText,
  Sparkles,
  Gauge,
  Upload,
  ArrowRight,
  Activity,
  ChevronRight,
  Loader2,
} from "lucide-react";
import { StatCard } from "@/components/dashboard/stat-card";
import { GlassCard } from "@/components/glass-card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useQuery } from "@tanstack/react-query";
import { getUser } from "@/lib/auth";
import { getDashboardData, getHistory } from "@/services/resume";
import { getJobTitleAndCompany } from "@/lib/utils";

export const Route = createFileRoute("/dashboard/")({
  head: () => ({
    meta: [
      { title: "Dashboard — CareerForge AI" },
      { name: "description", content: "Your resume analytics at a glance." },
      { property: "og:title", content: "Dashboard — CareerForge AI" },
      { property: "og:description", content: "Your resume analytics at a glance." },
    ],
  }),
  component: DashboardHome,
});

function DashboardHome() {
  const user = getUser();
  const userId = user?.id;

  if (!user || !userId) {
    return (
      <div className="flex h-[50vh] items-center justify-center">
        <div className="text-center">
          <div className="text-lg font-semibold">Please log in</div>
          <p className="mt-2 text-muted-foreground">You need to be logged in to view the dashboard.</p>
        </div>
      </div>
    );
  }

  const { data: dbData, isLoading: dbLoading } = useQuery({
    queryKey: ["dashboard", userId],
    queryFn: () => getDashboardData(userId!),
    enabled: !!userId,
  });

  const { data: histData, isLoading: histLoading } = useQuery({
    queryKey: ["history", userId],
    queryFn: () => getHistory(userId!),
    enabled: !!userId,
  });

  if (dbLoading || histLoading) {
    return (
      <div className="flex h-[50vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary-glow" />
      </div>
    );
  }

  const stats = dbData || {
    totalResumes: 0,
    totalAnalyses: 0,
    averageATS: 0,
    latestAnalysis: null,
  };

  const historyList = histData || [];

  const bestMatch = historyList.length > 0
    ? Math.max(...historyList.map((a) => a.matchPercentage ?? 0))
    : 0;

  const latest = stats.latestAnalysis;
  const parsedLatest = latest ? getJobTitleAndCompany(latest.jobDescription) : null;

  const activities = historyList.slice(0, 4).map((a) => {
    const { jobTitle, company } = getJobTitleAndCompany(a.jobDescription);
    return {
      id: a.id,
      label: `Analyzed resume for ${jobTitle} at ${company}`,
      time: new Date(a.createdAt).toLocaleDateString(),
    };
  });

  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
        <h1 className="font-display text-3xl font-semibold tracking-tight md:text-4xl">
          Welcome back, {user.name ? user.name.split(" ")[0] : "User"}
        </h1>
        <p className="mt-1 text-muted-foreground">Here's your resume analytics overview.</p>
      </motion.div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total resumes" value={stats.totalResumes} hint="Uploaded PDF files" icon={FileText} />
        <StatCard label="Total analyses" value={stats.totalAnalyses} hint="Job matching processes" icon={Sparkles} />
        <StatCard label="Avg ATS score" value={stats.averageATS} hint="Out of 100 points" icon={Gauge} tone="success" />
        <StatCard label="Best match %" value={`${bestMatch}%`} hint="Across all job descriptions" icon={Activity} tone="warning" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* Latest analysis */}
        <GlassCard className="lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <div className="text-xs uppercase tracking-wider text-muted-foreground">Latest analysis</div>
              <div className="font-display text-xl font-semibold">
                {latest && parsedLatest
                  ? `${parsedLatest.jobTitle} · ${parsedLatest.company}`
                  : "No analysis run yet"}
              </div>
            </div>
            {latest && (
              <Button asChild variant="ghost" size="sm" className="rounded-full">
                <Link to="/dashboard/analysis/$id" params={{ id: latest.id }}>
                  Open <ChevronRight className="ml-1 h-4 w-4" />
                </Link>
              </Button>
            )}
          </div>
          {latest && parsedLatest ? (
            <>
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-xl border border-border/60 bg-card/40 p-4">
                  <div className="text-xs text-muted-foreground">ATS Score</div>
                  <div className="mt-1 font-display text-3xl font-semibold text-primary-glow">{latest.atsScore}</div>
                </div>
                <div className="rounded-xl border border-border/60 bg-card/40 p-4">
                  <div className="text-xs text-muted-foreground">Match</div>
                  <div className="mt-1 font-display text-3xl font-semibold text-success">{latest.matchPercentage}%</div>
                </div>
                <div className="rounded-xl border border-border/60 bg-card/40 p-4">
                  <div className="text-xs text-muted-foreground">Missing keywords</div>
                  <div className="mt-1 font-display text-3xl font-semibold text-warning">
                    {Array.isArray(latest.missingKeywords) ? latest.missingKeywords.length : 0}
                  </div>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {Array.isArray(latest.skillsFound) &&
                  latest.skillsFound.slice(0, 6).map((s: string) => (
                    <Badge key={s} variant="secondary" className="rounded-full bg-primary/10 text-primary-glow">
                      {s}
                    </Badge>
                  ))}
              </div>
            </>
          ) : (
            <div className="py-8 text-center text-sm text-muted-foreground">
              Please upload a resume and paste a job description to get started.
            </div>
          )}
        </GlassCard>

        {/* Quick upload */}
        <GlassCard>
          <div className="text-xs uppercase tracking-wider text-muted-foreground">Quick upload</div>
          <div className="mt-1 font-display text-xl font-semibold">Analyze a new resume</div>
          <p className="mt-2 text-sm text-muted-foreground">Drop a PDF and paste the JD to score in seconds.</p>
          <Button asChild className="glow-primary mt-6 w-full rounded-xl bg-primary hover:bg-primary/90">
            <Link to="/dashboard/upload">
              <Upload className="mr-2 h-4 w-4" /> Upload resume
            </Link>
          </Button>
          <Button asChild variant="ghost" className="mt-2 w-full rounded-xl">
            <Link to="/dashboard/history">Browse history <ArrowRight className="ml-1 h-4 w-4" /></Link>
          </Button>
        </GlassCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <GlassCard>
          <div className="mb-3 flex items-center justify-between">
            <div className="font-display text-lg font-semibold">Recent activity</div>
          </div>
          {activities.length > 0 ? (
            <ul className="divide-y divide-border/60">
              {activities.map((e) => (
                <li key={e.id} className="flex items-center gap-3 py-3">
                  <span className="grid h-8 w-8 place-items-center rounded-lg bg-primary/15 ring-1 ring-primary/30">
                    <Sparkles className="h-4 w-4 text-primary-glow" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm">{e.label}</div>
                    <div className="text-xs text-muted-foreground">{e.time}</div>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <div className="py-8 text-center text-sm text-muted-foreground">No recent activities.</div>
          )}
        </GlassCard>

        <GlassCard>
          <div className="mb-3 flex items-center justify-between">
            <div className="font-display text-lg font-semibold">Resume history</div>
            <Button asChild variant="ghost" size="sm" className="rounded-full">
              <Link to="/dashboard/history">View all <ChevronRight className="ml-1 h-4 w-4" /></Link>
            </Button>
          </div>
          {historyList.length > 0 ? (
            <ul className="space-y-2">
              {historyList.slice(0, 4).map((r) => {
                const { jobTitle } = getJobTitleAndCompany(r.jobDescription);
                return (
                  <li key={r.id} className="flex items-center gap-3 rounded-xl border border-border/60 bg-card/40 p-3 transition-colors hover:border-primary/30">
                    <span className="grid h-9 w-9 place-items-center rounded-lg bg-primary/10">
                      <FileText className="h-4 w-4 text-primary-glow" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium">{r.resume?.fileName || "Resume.pdf"}</div>
                      <div className="text-xs text-muted-foreground">
                        {new Date(r.createdAt).toLocaleDateString()} · ATS: {r.atsScore}
                      </div>
                    </div>
                    <Badge
                      variant="secondary"
                      className="rounded-full bg-success/15 text-success"
                    >
                      analyzed
                    </Badge>
                  </li>
                );
              })}
            </ul>
          ) : (
            <div className="py-8 text-center text-sm text-muted-foreground">No resumes uploaded yet.</div>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
