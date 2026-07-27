import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getJobTitleAndCompany(jd: string | null | undefined) {
  if (!jd) return { jobTitle: "Resume Analysis", company: "General" };
  const lines = jd.split("\n").map(l => l.trim()).filter(Boolean);
  if (lines.length === 0) return { jobTitle: "Resume Analysis", company: "General" };
  
  let jobTitle = "";
  let company = "";
  for (const line of lines) {
    const lower = line.toLowerCase();
    if (lower.startsWith("job title:") || lower.startsWith("title:")) {
      const idx = line.indexOf(":");
      jobTitle = line.slice(idx + 1).trim();
    } else if (lower.startsWith("company:") || lower.startsWith("organization:")) {
      const idx = line.indexOf(":");
      company = line.slice(idx + 1).trim();
    }
  }

  if (!jobTitle) {
    const firstLine = lines[0];
    if (firstLine.length < 50) {
      jobTitle = firstLine;
    } else {
      jobTitle = firstLine.split(" ").slice(0, 4).join(" ") + "...";
    }
  }
  if (!company) {
    company = "JD Match";
  }
  return { jobTitle, company };
}
