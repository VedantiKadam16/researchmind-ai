"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuth, UserButton } from "@clerk/nextjs";
import { ArrowLeft, Brain, Download, Send, Loader2, Sparkles, MessageSquare } from "lucide-react";

interface Paper {
  id: string;
  filename: string;
  s3_url: string;
  title: string | null;
  abstract: string | null;
  word_count: number;
}

interface Message {
  id?: string;
  role: "user" | "assistant";
  content: string;
}

interface ChatSession {
  id: string;
  messages?: Message[];
}

interface ChatSource {
  text: string;
  chunk_id?: number;
  score?: number;
}

interface AgentAnalysis {
  summary: string;
  research_gaps: string;
  literature_review: string;
  recommendations: Array<{ title: string; reason: string }>;
}

type AnalysisResult =
  | { status: "pending" }
  | { status: "ready"; analysis: AgentAnalysis };

type CitationStyle = "apa" | "mla" | "ieee" | "chicago";

interface FormattedCitation {
  raw_reference: string;
  formatted_citation: string;
}

export default function PaperWorkspace() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { getToken, isLoaded, userId } = useAuth();
  
  const [paper, setPaper] = useState<Paper | null>(null);
  const [activeTab, setActiveTab] = useState<"summary" | "gaps" | "lit" | "recs">("summary");
  
  // Chat state
  const [chatId, setChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [query, setQuery] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [chatSources, setChatSources] = useState<ChatSource[]>([]);

  // Agent analyses state
  const [analysis, setAnalysis] = useState<AgentAnalysis | null>(null);
  const [analysisPending, setAnalysisPending] = useState(true);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [exportLoading, setExportLoading] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [citationStyle, setCitationStyle] = useState<CitationStyle>("apa");
  const [citations, setCitations] = useState<FormattedCitation[]>([]);
  const [citationLoading, setCitationLoading] = useState(false);
  const [citationError, setCitationError] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  // Scroll to bottom of chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Fetch paper details & initialize chat session
  const loadWorkspace = useCallback(async () => {
    const token = await getToken();
    if (!token) {
      throw new Error("Your sign-in session has expired.");
    }

    const headers = { Authorization: `Bearer ${token}` };
    const paperRes = await fetch(`${apiBaseUrl}/api/v1/papers/${id}`, { headers });
    if (!paperRes.ok) throw new Error("Could not find paper details");
    const paperData = (await paperRes.json()) as Paper;

    const chatsRes = await fetch(`${apiBaseUrl}/api/v1/chats/paper/${id}`, { headers });
    if (!chatsRes.ok) throw new Error("Could not load paper chats");
    const chats = (await chatsRes.json()) as ChatSession[];
    let chat = chats[0];

    if (!chat) {
      const createChatRes = await fetch(`${apiBaseUrl}/api/v1/chats/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          paper_id: id,
          title: `Chat - ${paperData.filename.slice(0, 30)}`,
        }),
      });
      if (!createChatRes.ok) throw new Error("Could not create a chat for this paper");
      chat = (await createChatRes.json()) as ChatSession;
    }

    return { paper: paperData, chat };
  }, [id, getToken, apiBaseUrl]);

  const loadAnalysis = useCallback(async (): Promise<AnalysisResult> => {
    const token = await getToken();
    if (!token) {
      throw new Error("Your sign-in session has expired.");
    }

    const analysisRes = await fetch(`${apiBaseUrl}/api/v1/agents/analysis/${id}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (analysisRes.status === 202) return { status: "pending" };
    if (!analysisRes.ok) throw new Error("Could not fetch analysis");
    return {
      status: "ready",
      analysis: (await analysisRes.json()) as AgentAnalysis,
    };
  }, [id, getToken, apiBaseUrl]);

  useEffect(() => {
    if (!isLoaded || !userId) return;

    let active = true;
    let retryTimer: ReturnType<typeof setTimeout>;

    const initialize = async () => {
      try {
        const workspace = await loadWorkspace();
        if (!active) return;
        setPaper(workspace.paper);
        setChatId(workspace.chat.id);
        setMessages(workspace.chat.messages || []);
      } catch (error: unknown) {
        console.error(error);
        if (active) router.push("/dashboard");
      }
    };

    const pollAnalysis = async () => {
      try {
        const result = await loadAnalysis();
        if (!active) return;
        if (result.status === "pending") {
          retryTimer = setTimeout(() => void pollAnalysis(), 5000);
          return;
        }
        setAnalysis(result.analysis);
        setAnalysisPending(false);
      } catch (error: unknown) {
        console.error(error);
        if (!active) return;
        setAnalysisError("Paper analysis could not be retrieved.");
        setAnalysisPending(false);
      }
    };

    void initialize();
    void pollAnalysis();
    return () => {
      active = false;
      clearTimeout(retryTimer);
    };
  }, [isLoaded, userId, loadWorkspace, loadAnalysis, router]);

  // Send message
  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim() || !chatId || chatLoading) return;

    const userMessageContent = query;
    setQuery("");
    setMessages(prev => [...prev, { role: "user", content: userMessageContent }]);
    setChatLoading(true);

    try {
      const token = await getToken();
      if (!token) {
        throw new Error("Your sign-in session has expired. Please sign in again.");
      }
      const res = await fetch(`${apiBaseUrl}/api/v1/chats/${chatId}/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({ message: userMessageContent })
      });

      if (!res.ok) throw new Error("Failed to send message");
      
      const data = (await res.json()) as { response: string; sources?: ChatSource[] };
      setMessages(prev => [...prev, { role: "assistant", content: data.response }]);
      setChatSources(data.sources || []);
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { role: "assistant", content: "Error communicating with the RAG endpoint. Please try again." }]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleExportAnalysis = async () => {
    setExportLoading(true);
    setExportError(null);
    try {
      const token = await getToken();
      if (!token) throw new Error("Authentication required.");
      const response = await fetch(`${apiBaseUrl}/api/v1/papers/${id}/export`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error("Analysis export is unavailable.");

      const fileUrl = window.URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = fileUrl;
      link.download = "researchmind-analysis.md";
      link.click();
      window.URL.revokeObjectURL(fileUrl);
    } catch {
      setExportError("Could not export the analysis. It may still be generating.");
    } finally {
      setExportLoading(false);
    }
  };

  const handleFormatCitations = async () => {
    setCitationLoading(true);
    setCitationError(null);
    setCitations([]);
    try {
      const token = await getToken();
      if (!token) throw new Error("Authentication required.");
      const response = await fetch(`${apiBaseUrl}/api/v1/papers/${id}/citations`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ style: citationStyle }),
      });
      if (!response.ok) throw new Error("Citation formatting is unavailable.");
      const result = (await response.json()) as { citations: FormattedCitation[] };
      setCitations(result.citations);
      if (result.citations.length === 0) {
        setCitationError("No bibliography section was found in this paper.");
      }
    } catch {
      setCitationError("Could not format citations. Check the paper and AI service configuration.");
    } finally {
      setCitationLoading(false);
    }
  };

  if (!paper) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-slate-950 text-slate-500 gap-2">
        <Loader2 className="w-8 h-8 animate-spin text-violet-500" />
        Loading paper workspace...
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen bg-slate-950 text-slate-100 overflow-hidden">
      {/* Top Header */}
      <header className="border-b border-slate-900 bg-slate-950/80 h-16 flex items-center justify-between px-6 flex-shrink-0 z-20 backdrop-blur-md">
        <div className="flex items-center gap-4">
          <Link 
            href="/dashboard" 
            className="p-1.5 hover:bg-slate-900 border border-slate-800 rounded-lg text-slate-400 hover:text-slate-200 transition-all flex items-center gap-1.5 text-xs"
          >
            <ArrowLeft className="w-4 h-4" /> Library
          </Link>
          <div className="flex items-center gap-2">
            <div className="p-1 bg-violet-600/10 rounded border border-violet-500/20">
              <Brain className="w-4 h-4 text-violet-400" />
            </div>
            <h1 className="font-bold text-sm text-slate-200 max-w-xs md:max-w-md line-clamp-1">
              {paper.title || paper.filename}
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={handleExportAnalysis}
            disabled={!analysis || analysisPending || exportLoading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 px-3 py-2 text-xs text-slate-300 transition-colors hover:border-violet-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {exportLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            Export analysis
          </button>
          <UserButton />
        </div>
      </header>

      {/* Main Panel Side-By-Side Workspace */}
      <div className="flex-1 flex flex-col md:flex-row overflow-hidden relative">
        
        {/* Left Side: RAG Chat */}
        <div className="w-full md:w-1/2 flex flex-col border-b md:border-b-0 md:border-r border-slate-900 bg-slate-950 h-1/2 md:h-full overflow-hidden">
          <div className="p-4 border-b border-slate-900 bg-slate-900/10 flex items-center justify-between flex-shrink-0">
            <span className="text-xs font-semibold text-slate-300 flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-cyan-400" />
              Paper-focused chat
            </span>
            <span className="text-[10px] text-slate-500">
              Uses retrieved paper passages when available
            </span>
          </div>

          {/* Messages Area */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 && (
              <div className="flex flex-col items-center justify-center h-full text-center text-slate-500 px-6">
                <Brain className="w-10 h-10 text-slate-700 mb-3" />
                <h3 className="font-semibold text-slate-400 text-sm">Chat with this Research Document</h3>
                <p className="text-[11px] text-slate-500 max-w-xs mt-1">
                  Ask about the methodology, findings, constraints, or conclusions of the paper.
                </p>
              </div>
            )}
            
            {messages.map((msg, idx) => (
              <div 
                key={idx} 
                className={`flex gap-3 max-w-[85%] ${msg.role === "user" ? "ml-auto flex-row-reverse" : "mr-auto"}`}
              >
                <div className={`p-3 rounded-2xl text-sm leading-relaxed ${
                  msg.role === "user" 
                    ? "bg-violet-600/90 text-white rounded-tr-none" 
                    : "bg-slate-900/60 border border-slate-900 text-slate-200 rounded-tl-none"
                }`}>
                  {msg.content}
                </div>
              </div>
            ))}

            {chatLoading && (
              <div className="flex gap-3 mr-auto max-w-[85%]">
                <div className="p-3 bg-slate-900/40 border border-slate-900 text-slate-400 rounded-2xl rounded-tl-none text-xs flex items-center gap-2">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  RAG pipeline retrieving vector context...
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </div>

          {/* Source context footer (if search was performed) */}
          {chatSources.length > 0 && (
            <div className="px-4 py-2 bg-slate-900/20 border-t border-slate-900 text-[10px] text-slate-500 flex flex-wrap gap-2 flex-shrink-0">
              <span className="font-semibold">References matched:</span>
              {chatSources.map((src, i) => (
                <span key={i} className="bg-slate-900 border border-slate-800 px-1.5 py-0.5 rounded text-slate-400" title={src.text}>
                  Chunk {src.chunk_id ?? i + 1}
                  {typeof src.score === "number" && ` (${Math.round(src.score * 100)}%)`}
                </span>
              ))}
            </div>
          )}

          {/* Message Input bar */}
          <form onSubmit={handleSendMessage} className="p-4 border-t border-slate-900 bg-slate-950 flex-shrink-0">
            <div className="flex gap-2 bg-slate-900/60 border border-slate-800 rounded-xl p-1 focus-within:border-violet-500/50 transition-all">
              <input
                type="text"
                placeholder="Ask ResearchMind AI about this paper..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="flex-1 bg-transparent px-3 py-2 text-sm focus:outline-none placeholder-slate-500"
                disabled={chatLoading}
              />
              <button
                type="submit"
                disabled={!query.trim() || chatLoading}
                className="p-2 bg-violet-600 hover:bg-violet-500 disabled:bg-slate-800 disabled:text-slate-600 text-white rounded-lg transition-all"
              >
                <Send className="w-4 h-4" />
              </button>
            </div>
          </form>
        </div>

        {/* Right Side: Agent Analysis */}
        <div className="w-full md:w-1/2 flex flex-col bg-slate-950/20 h-1/2 md:h-full overflow-hidden">
          
          {/* Tab bar header */}
          <div className="flex border-b border-slate-900 bg-slate-950 flex-shrink-0">
            {(["summary", "gaps", "lit", "recs"] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`flex-1 py-4 text-xs font-semibold border-b-2 capitalize transition-all ${
                  activeTab === tab 
                    ? "border-violet-500 text-violet-400 bg-violet-500/5" 
                    : "border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-900/30"
                }`}
              >
                {tab === "lit" ? "Lit Review" : tab === "recs" ? "Recommendations" : tab === "gaps" ? "Research Gaps" : "Summary"}
              </button>
            ))}
          </div>

          {/* Analysis View Content */}
          <div className="flex-1 overflow-y-auto p-6">
            {analysisPending ? (
              <div className="flex flex-col items-center justify-center h-full text-center text-slate-500 gap-3">
                <Loader2 className="w-8 h-8 animate-spin text-violet-500" />
                <h4 className="font-semibold text-slate-300 text-sm">Preparing paper analysis</h4>
                <p className="text-[11px] text-slate-500 max-w-xs leading-relaxed">
                  Summary, research-gap, and literature analysis may take a little while.
                </p>
              </div>
            ) : analysisError ? (
              <div className="text-center py-20 text-red-400 text-sm">
                {analysisError}
              </div>
            ) : !analysis ? (
              <div className="text-center py-20 text-slate-500 text-sm">
                No analysis data found.
              </div>
            ) : (
              <div className="prose prose-invert max-w-none text-slate-300 text-sm leading-relaxed space-y-4">
                {activeTab === "summary" && (
                  <div className="bg-slate-900/20 border border-slate-900/60 p-5 rounded-2xl">
                    <h3 className="text-base font-bold text-slate-100 mb-4 flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-violet-400" /> Summary Report
                    </h3>
                    <div className="whitespace-pre-line text-slate-300 whitespace-pre-wrap">{analysis.summary}</div>
                  </div>
                )}
                
                {activeTab === "gaps" && (
                  <div className="bg-slate-900/20 border border-slate-900/60 p-5 rounded-2xl">
                    <h3 className="text-base font-bold text-slate-100 mb-4 flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-fuchsia-400" /> Peer Review: Identified Research Gaps
                    </h3>
                    <div className="whitespace-pre-line text-slate-300 whitespace-pre-wrap">{analysis.research_gaps}</div>
                  </div>
                )}

                {activeTab === "lit" && (
                  <div className="bg-slate-900/20 border border-slate-900/60 p-5 rounded-2xl">
                    <h3 className="text-base font-bold text-slate-100 mb-4 flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-cyan-400" /> State of the Art Literature Context
                    </h3>
                    <div className="whitespace-pre-line text-slate-300 whitespace-pre-wrap">{analysis.literature_review}</div>
                  </div>
                )}

                {activeTab === "recs" && (
                  <div className="space-y-4">
                    <h3 className="text-base font-bold text-slate-100 mb-2 flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-emerald-400" /> Next Action Recommendations
                    </h3>
                    <div className="grid grid-cols-1 gap-3">
                      {analysis.recommendations && analysis.recommendations.map((rec, i) => (
                        <div key={i} className="p-4 bg-slate-900/40 border border-slate-900/60 rounded-xl">
                          <h4 className="font-semibold text-slate-200 text-sm">{rec.title}</h4>
                          <p className="text-xs text-slate-400 mt-2 leading-relaxed">{rec.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
            <section className="mt-8 rounded-2xl border border-slate-900/60 bg-slate-900/20 p-5">
              <h3 className="mb-2 font-semibold text-slate-100">Citation formatting</h3>
              <p className="mb-4 text-xs text-slate-500">
                Extracts references from this PDF and formats entries with AI. Review each citation before use.
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <label htmlFor="citation-style" className="sr-only">Citation style</label>
                <select
                  id="citation-style"
                  value={citationStyle}
                  onChange={(event) => setCitationStyle(event.target.value as CitationStyle)}
                  className="rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-slate-200"
                >
                  <option value="apa">APA</option>
                  <option value="mla">MLA</option>
                  <option value="ieee">IEEE</option>
                  <option value="chicago">Chicago</option>
                </select>
                <button
                  type="button"
                  onClick={handleFormatCitations}
                  disabled={citationLoading}
                  className="rounded-lg bg-cyan-700 px-3 py-2 text-xs font-medium text-white hover:bg-cyan-600 disabled:opacity-50"
                >
                  {citationLoading ? "Formatting..." : "Extract and format"}
                </button>
              </div>
              {citationError && <p role="alert" className="mt-3 text-xs text-amber-300">{citationError}</p>}
              {citations.length > 0 && (
                <ol className="mt-4 space-y-3">
                  {citations.map((citation, index) => (
                    <li key={`${citation.raw_reference}-${index}`} className="border-t border-slate-800 pt-3">
                      <p className="text-sm text-slate-200">{citation.formatted_citation}</p>
                      <p className="mt-1 text-xs text-slate-500">Source: {citation.raw_reference}</p>
                    </li>
                  ))}
                </ol>
              )}
            </section>
            {exportError && <p role="alert" className="mt-3 text-xs text-amber-300">{exportError}</p>}
          </div>
        </div>

      </div>
    </div>
  );
}
