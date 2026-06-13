"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuth, UserButton } from "@clerk/nextjs";
import { 
  ArrowLeft, Brain, Send, Loader2, Sparkles, MessageSquare, 
  BookOpen, EyeOff, CheckCircle2, ChevronRight, FileText 
} from "lucide-react";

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

interface AgentAnalysis {
  summary: string;
  research_gaps: string;
  literature_review: string;
  recommendations: Array<{ title: string; reason: string }>;
}

export default function PaperWorkspace() {
  const { id } = useParams() as { id: string };
  const router = useRouter();
  const { getToken, isLoaded, userId } = useAuth();
  
  const [paper, setPaper] = useState<Paper | null>(null);
  const [activeTab, setActiveTab] = useState<"summary" | "gaps" | "lit" | "recs">("summary");
  
  // Chat state
  const [chatId, setChatId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [query, setQuery] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [chatSources, setChatSources] = useState<any[]>([]);

  // Agent analyses state
  const [analysis, setAnalysis] = useState<AgentAnalysis | null>(null);
  const [analysisPending, setAnalysisPending] = useState(true);
  const [analysisError, setAnalysisError] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  // Scroll to bottom of chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Fetch paper details & initialize chat session
  const initializeWorkspace = useCallback(async () => {
    try {
      const token = await getToken();
      if (!token) return;

      // 1. Fetch paper metadata
      const paperRes = await fetch(`${apiBaseUrl}/api/v1/papers/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!paperRes.ok) throw new Error("Could not find paper details");
      const paperData = await paperRes.json();
      setPaper(paperData);

      // 2. Fetch existing chats or create a new one
      const chatsRes = await fetch(`${apiBaseUrl}/api/v1/chats/paper/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (chatsRes.ok) {
        const chats = await chatsRes.json();
        if (chats.length > 0) {
          setChatId(chats[0].id);
          // Set initial chat messages
          setMessages(chats[0].messages || []);
        } else {
          // Create new chat
          const createChatRes = await fetch(`${apiBaseUrl}/api/v1/chats/`, {
            method: "POST",
            headers: { 
              "Content-Type": "application/json",
              Authorization: `Bearer ${token}` 
            },
            body: JSON.stringify({ paper_id: id, title: `Chat - ${paperData.filename.slice(0, 30)}` })
          });
          if (createChatRes.ok) {
            const newChat = await createChatRes.json();
            setChatId(newChat.id);
            setMessages([]);
          }
        }
      }
    } catch (err: any) {
      console.error(err);
      router.push("/dashboard");
    }
  }, [id, getToken, apiBaseUrl, router]);

  // Fetch agent analysis (with polling)
  const fetchAnalysis = useCallback(async () => {
    try {
      const token = await getToken();
      if (!token) return;

      const analysisRes = await fetch(`${apiBaseUrl}/api/v1/agents/analysis/${id}`, {
        headers: { Authorization: `Bearer ${token}` }
      });

      if (analysisRes.status === 202) {
        // Asynchronous agent review processing is still running
        setAnalysisPending(true);
        // Poll again in 5 seconds
        setTimeout(fetchAnalysis, 5000);
      } else if (analysisRes.status === 200) {
        const data = await analysisRes.json();
        setAnalysis(data);
        setAnalysisPending(false);
      } else {
        throw new Error("Could not fetch analysis");
      }
    } catch (err: any) {
      console.error(err);
      setAnalysisError("Agent analysis could not be retrieved.");
      setAnalysisPending(false);
    }
  }, [id, getToken, apiBaseUrl]);

  useEffect(() => {
    if (isLoaded && userId) {
      initializeWorkspace();
      fetchAnalysis();
    }
  }, [isLoaded, userId, initializeWorkspace, fetchAnalysis]);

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
      const res = await fetch(`${apiBaseUrl}/api/v1/chats/${chatId}/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({ message: userMessageContent })
      });

      if (!res.ok) throw new Error("Failed to send message");
      
      const data = await res.json();
      setMessages(prev => [...prev, { role: "assistant", content: data.response }]);
      setChatSources(data.sources || []);
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { role: "assistant", content: "Error communicating with the RAG endpoint. Please try again." }]);
    } finally {
      setChatLoading(false);
    }
  };

  if (!paper) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-slate-950 text-slate-500 gap-2">
        <Loader2 className="w-8 h-8 animate-spin text-violet-500" />
        Initialising RAG agent workspace...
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
              High-Fidelity RAG Chat
            </span>
            <span className="text-[10px] text-slate-500">
              Grounded in paper context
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
                  Chunk {src.chunk_id} ({Math.round(src.score * 100)}%)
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
                <h4 className="font-semibold text-slate-300 text-sm">Collaborative AI Agent Session Active</h4>
                <p className="text-[11px] text-slate-500 max-w-xs leading-relaxed">
                  Our Summarizer, Research Gap Critic, and Literature Review agents are parsing sections of the paper. This takes about 10-15 seconds.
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
          </div>
        </div>

      </div>
    </div>
  );
}
