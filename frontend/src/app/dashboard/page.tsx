"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useAuth, UserButton } from "@clerk/nextjs";
import {
  FileText, Upload, Trash2, ArrowRight, Brain, Loader2, RefreshCw
} from "lucide-react";

const MAX_PDF_UPLOAD_BYTES = 25 * 1024 * 1024;

interface Paper {
  id: string;
  filename: string;
  s3_url: string;
  title: string | null;
  abstract: string | null;
  word_count: number;
  char_count: number;
  created_at: string;
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export default function Dashboard() {
  const { getToken, isLoaded, userId } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  const loadPapers = useCallback(async (): Promise<Paper[]> => {
    const token = await getToken();
    if (!token) throw new Error("Your sign-in session has expired.");

    const response = await fetch(`${apiBaseUrl}/api/v1/papers/`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error("Failed to fetch papers");
    return (await response.json()) as Paper[];
  }, [getToken, apiBaseUrl]);

  const fetchPapers = useCallback(async () => {
    try {
      const data = await loadPapers();
      setPapers(data);
      setError(null);
    } catch (error: unknown) {
      console.error(error);
      setError("Could not load your research workspace. Check backend connection.");
    } finally {
      setLoading(false);
    }
  }, [loadPapers]);

  useEffect(() => {
    if (!isLoaded || !userId) return;

    let active = true;
    void loadPapers()
      .then((data) => {
        if (!active) return;
        setPapers(data);
        setError(null);
      })
      .catch((error: unknown) => {
        console.error(error);
        if (active) {
          setError("Could not load your research workspace. Check backend connection.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isLoaded, userId, loadPapers]);

  // Handle Drag and Drop
  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const uploadFile = async (file: File) => {
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please drop/select a valid PDF document.");
      return;
    }
    if (file.size > MAX_PDF_UPLOAD_BYTES) {
      setError("PDF files must be 25 MiB or smaller.");
      return;
    }

    setUploading(true);
    setUploadStatus("Uploading PDF...");
    setError(null);

    try {
      const token = await getToken();
      if (!token) {
        throw new Error("Your sign-in session has expired. Please sign in again.");
      }
      const formData = new FormData();
      formData.append("file", file);

      const response = await fetch(`${apiBaseUrl}/api/v1/papers/upload`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      });

      if (!response.ok) {
        const message =
          response.status === 400
            ? "Only PDF files are supported."
            : response.status === 413
              ? "PDF files must be 25 MiB or smaller."
              : response.status === 422
                ? "Unable to process this PDF. Check the file and try again."
                : "Upload failed. Please try again.";
        throw new Error(message);
      }

      setUploadStatus("Processing PDF text and preparing its analysis...");
      // Delay slightly for backend background tasks to start
      await new Promise(r => setTimeout(r, 2000));
      
      setUploadStatus("Done!");
      await fetchPapers();
    } catch (error: unknown) {
      console.error(error);
      setError(getErrorMessage(error, "An error occurred during file upload."));
    } finally {
      setUploading(false);
      setUploadStatus("");
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      uploadFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      uploadFile(e.target.files[0]);
      e.target.value = "";
    }
  };

  // Delete Paper
  const handleDelete = async (paperId: string, e: React.MouseEvent) => {
    e.preventDefault(); // Prevent navigating to paper page
    e.stopPropagation();

    if (!confirm("Are you sure you want to delete this paper and its chats/analyses?")) return;

    try {
      const token = await getToken();
      if (!token) {
        throw new Error("Your sign-in session has expired. Please sign in again.");
      }
      const response = await fetch(`${apiBaseUrl}/api/v1/papers/${paperId}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        throw new Error("Failed to delete paper");
      }

      setPapers(prev => prev.filter(p => p.id !== paperId));
    } catch (error: unknown) {
      console.error(error);
      alert(`Error deleting paper: ${getErrorMessage(error, "Please try again.")}`);
    }
  };

  return (
    <div className="flex flex-col min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="border-b border-slate-900 bg-slate-950/80 sticky top-0 z-30 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link href="/" className="flex items-center gap-2">
              <div className="p-1 bg-violet-600/10 rounded border border-violet-500/20">
                <Brain className="w-5 h-5 text-violet-400" />
              </div>
              <span className="font-bold text-base bg-gradient-to-r from-violet-300 to-cyan-300 bg-clip-text text-transparent">
                ResearchMind Workspace
              </span>
            </Link>
          </div>
          
          <div className="flex items-center gap-4">
            <Link
              href="/research"
              className="text-xs text-slate-400 transition-colors hover:text-violet-300"
            >
              Research tools
            </Link>
            <button 
              onClick={fetchPapers} 
              className="p-1.5 text-slate-400 hover:text-slate-200 transition-colors"
              title="Refresh Workspace"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
            <UserButton />
          </div>
        </div>
      </header>

      {/* Main Workspace */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-8 flex flex-col md:flex-row gap-8">
        
        {/* Left Side: Upload & Info */}
        <div className="w-full md:w-80 flex-shrink-0 flex flex-col gap-6">
          <div className="bg-slate-900/40 border border-slate-900 rounded-2xl p-6">
            <h2 className="font-semibold text-slate-200 mb-2">Upload Research Document</h2>
            <p className="text-slate-400 text-xs mb-4">
              Upload a PDF to extract its text and prepare it for analysis and paper-focused chat.
            </p>

            {/* Drag and Drop Zone */}
            <div 
              onDragEnter={handleDrag}
              onDragOver={handleDrag}
              onDragLeave={handleDrag}
              onDrop={handleDrop}
              className={`relative border-2 border-dashed rounded-xl p-8 text-center flex flex-col items-center justify-center cursor-pointer transition-all ${
                dragActive ? "border-violet-500 bg-violet-500/5" : "border-slate-800 hover:border-slate-700 bg-slate-950/40"
              } ${uploading ? "pointer-events-none opacity-50" : ""}`}
            >
              <input 
                type="file" 
                id="file-upload" 
                className="hidden" 
                accept=".pdf" 
                onChange={handleFileInput}
                disabled={uploading}
              />
              <label htmlFor="file-upload" className="cursor-pointer w-full h-full flex flex-col items-center justify-center">
                {uploading ? (
                  <Loader2 className="w-8 h-8 text-violet-400 animate-spin mb-3" />
                ) : (
                  <Upload className="w-8 h-8 text-slate-400 mb-3" />
                )}
                <span className="text-xs font-semibold text-violet-400 hover:text-violet-300">
                  {uploading ? "Processing..." : "Select PDF File"}
                </span>
                <span className="text-[10px] text-slate-500 mt-1">
                  PDF up to 25 MiB · drag and drop or select
                </span>
              </label>
            </div>

            {uploadStatus && (
              <div className="mt-4 p-3 bg-violet-950/20 border border-violet-900/30 rounded-lg text-[11px] text-violet-300 flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {uploadStatus}
              </div>
            )}

            {error && (
              <div className="mt-4 p-3 bg-red-950/20 border border-red-900/30 rounded-lg text-[11px] text-red-400">
                {error}
              </div>
            )}
          </div>
        </div>

        {/* Right Side: Paper List */}
        <div className="flex-1">
          <div className="bg-slate-900/20 border border-slate-900 rounded-2xl p-6 min-h-[500px]">
            <h1 className="text-xl font-bold text-slate-200 mb-6 flex items-center gap-2">
              <FileText className="w-5 h-5 text-violet-400" />
              Academic Library
            </h1>

            {loading ? (
              <div className="flex flex-col items-center justify-center py-20 text-slate-500 text-sm gap-2">
                <Loader2 className="w-8 h-8 animate-spin text-violet-500" />
                Loading your library workspace...
              </div>
            ) : papers.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-20 border border-dashed border-slate-900 rounded-xl bg-slate-950/20 text-center px-4">
                <FileText className="w-12 h-12 text-slate-600 mb-4" />
                <h3 className="font-semibold text-slate-300 mb-1">Your Library is Empty</h3>
                <p className="text-xs text-slate-500 max-w-sm">
                  Get started by dragging a research paper PDF into the upload area on the left.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4">
                {papers.map((paper) => (
                  <Link 
                    key={paper.id} 
                    href={`/paper/${paper.id}`}
                    className="block p-5 bg-slate-900/40 border border-slate-900 hover:border-violet-900/25 rounded-xl hover:bg-slate-900/60 transition-all group relative"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex items-start gap-4">
                        <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-slate-400 group-hover:text-violet-400 group-hover:border-violet-950 transition-colors mt-0.5">
                          <FileText className="w-6 h-6" />
                        </div>
                        <div>
                          <h3 className="font-semibold text-slate-200 group-hover:text-white transition-colors line-clamp-1">
                            {paper.title || paper.filename}
                          </h3>
                          <p className="text-xs text-slate-400 mt-1 line-clamp-2 leading-relaxed">
                            {paper.abstract || "No abstract extracted."}
                          </p>
                          <div className="flex items-center gap-4 mt-3 text-[10px] text-slate-500">
                            <span>Uploaded on {new Date(paper.created_at).toLocaleDateString()}</span>
                            <span>•</span>
                            <span>{paper.word_count.toLocaleString()} words</span>
                          </div>
                        </div>
                      </div>
                      
                      <div className="flex items-center gap-2">
                        <button
                          onClick={(e) => handleDelete(paper.id, e)}
                          className="p-2 text-slate-500 hover:text-red-400 hover:bg-red-950/20 rounded-lg transition-colors border border-transparent hover:border-red-950/40"
                          title="Delete Paper"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                        <div className="p-2 text-slate-500 group-hover:text-violet-400 transition-colors">
                          <ArrowRight className="w-4 h-4" />
                        </div>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
