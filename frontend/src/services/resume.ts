import api from "./api";
import type { Analysis, Resume } from "@/types";

export interface DashboardData {
  totalResumes: number;
  totalAnalyses: number;
  averageATS: number;
  latestAnalysis: any;
}

export async function getDashboardData(userId: string): Promise<DashboardData> {
  const response = await api.get("/dashboard", {
    params: { userId },
  });
  return response.data.data;
}

export async function getHistory(userId: string): Promise<any[]> {
  const response = await api.get("/history", {
    params: { userId },
  });
  return response.data.data;
}

export async function getAnalysis(id: string): Promise<any> {
  const response = await api.get(`/analysis-details/${id}`);
  return response.data.data;
}

export async function uploadResume(userId: string, file: File): Promise<any> {
  const formData = new FormData();
  formData.append("resume", file);
  formData.append("userId", userId);

  const response = await api.post("/resume/upload", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });
  return response.data.data;
}

export async function analyzeResume(
  resumeId: string,
  userId: string,
  jobDescription: string
): Promise<any> {
  const response = await api.post("/analysis/analyze", {
    resumeId,
    userId,
    jobDescription,
  });
  return response.data.data;
}

export async function listResumes(): Promise<Resume[]> {
  return [];
}

export async function listAnalyses(): Promise<Analysis[]> {
  return [];
}
