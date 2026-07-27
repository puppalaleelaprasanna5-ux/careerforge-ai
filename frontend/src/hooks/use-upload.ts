import { useCallback, useState } from "react";

export interface UploadState {
  file: File | null;
  progress: number;
  status: "idle" | "uploading" | "done" | "error";
  error?: string;
}

export function useUpload() {
  const [state, setState] = useState<UploadState>({ file: null, progress: 0, status: "idle" });

  const setFile = useCallback((file: File | null) => {
    setState({ file, progress: 0, status: "idle" });
  }, []);

  const setProgress = useCallback((progress: number) => {
    setState((s) => ({ ...s, progress }));
  }, []);

  const setStatus = useCallback((status: UploadState["status"]) => {
    setState((s) => ({ ...s, status }));
  }, []);

  const setError = useCallback((error: string) => {
    setState((s) => ({ ...s, status: "error", error }));
  }, []);

  const reset = useCallback(() => setState({ file: null, progress: 0, status: "idle" }), []);

  return { ...state, setFile, setProgress, setStatus, setError, reset };
}
