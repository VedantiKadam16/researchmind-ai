import Link from "next/link";
import { ArrowRight, Brain, FileText, Sparkles, MessageSquare, Database } from "lucide-react";

export default function Home() {
  return (
    <div className="flex flex-col min-h-screen bg-slate-950 text-slate-100 selection:bg-violet-500/30 selection:text-violet-200 overflow-x-hidden">
      {/* Background decoration */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full max-w-7xl h-[600px] bg-[radial-gradient(circle_at_top,_var(--tw-gradient-stops))] from-violet-900/20 via-slate-950/0 to-slate-950/0 pointer-events-none z-0" />
      
      {/* Header */}
      <header className="relative z-10 border-b border-slate-900/80 bg-slate-950/50 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="p-1.5 bg-violet-600/10 rounded-lg border border-violet-500/20">
              <Brain className="w-6 h-6 text-violet-400" />
            </div>
            <span className="font-bold text-lg bg-gradient-to-r from-violet-300 to-cyan-300 bg-clip-text text-transparent">
              ResearchMind AI
            </span>
          </div>
          
          <nav className="flex items-center gap-4">
            <Link 
              href="/sign-in" 
              className="text-sm text-slate-400 hover:text-slate-200 transition-colors"
            >
              Sign In
            </Link>
            <Link 
              href="/dashboard" 
              className="px-4 py-1.5 bg-gradient-to-r from-violet-600 to-cyan-600 hover:from-violet-500 hover:to-cyan-500 text-sm font-semibold rounded-lg shadow-md shadow-violet-900/15 hover:shadow-violet-900/30 transition-all flex items-center gap-1.5"
            >
              Get Started <ArrowRight className="w-4 h-4" />
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1 relative z-10 max-w-7xl w-full mx-auto px-6 py-20 flex flex-col items-center justify-center text-center">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-violet-950/30 border border-violet-800/30 rounded-full text-xs text-violet-400 mb-6 animate-pulse">
          <Sparkles className="w-3.5 h-3.5" /> Introducing Production SaaS Mode
        </div>
        
        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight max-w-3xl leading-[1.15] mb-6">
          Analyze Research Papers with a{" "}
          <span className="bg-gradient-to-r from-violet-400 via-fuchsia-400 to-cyan-400 bg-clip-text text-transparent">
            Multi-Agent AI Team
          </span>
        </h1>
        
        <p className="text-lg text-slate-400 max-w-2xl mb-10 leading-relaxed">
          Upload any PDF. Our specialized AI agents collaborate to extract key insights, summarize structures, identify research gaps, and let you chat with the paper using high-fidelity RAG.
        </p>

        <div className="flex flex-col sm:flex-row gap-4 mb-20">
          <Link 
            href="/dashboard" 
            className="px-8 py-3.5 bg-gradient-to-r from-violet-600 to-cyan-600 hover:from-violet-500 hover:to-cyan-500 font-semibold rounded-xl shadow-lg shadow-violet-900/20 hover:shadow-violet-900/40 hover:-translate-y-0.5 transition-all flex items-center justify-center gap-2 text-base"
          >
            Launch Workspace <ArrowRight className="w-5 h-5" />
          </Link>
          <a 
            href="#features" 
            className="px-8 py-3.5 bg-slate-900/80 hover:bg-slate-800/80 border border-slate-800/60 rounded-xl font-semibold hover:-translate-y-0.5 transition-all flex items-center justify-center text-base"
          >
            Learn More
          </a>
        </div>

        {/* Feature Grid */}
        <section id="features" className="w-full pt-16 border-t border-slate-900">
          <h2 className="text-2xl sm:text-3xl font-bold mb-12 bg-gradient-to-r from-slate-200 to-slate-400 bg-clip-text text-transparent">
            Engineered for Production-Grade Research
          </h2>
          
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 text-left">
            {/* Feature 1 */}
            <div className="p-6 bg-slate-900/40 border border-slate-900 hover:border-violet-900/30 rounded-2xl hover:bg-slate-900/60 transition-all group">
              <div className="w-12 h-12 rounded-xl bg-violet-600/10 border border-violet-500/20 flex items-center justify-center mb-5 group-hover:bg-violet-600/20 transition-all">
                <FileText className="w-6 h-6 text-violet-400" />
              </div>
              <h3 className="font-semibold text-lg mb-2 text-slate-200">PDF Processing Pipeline</h3>
              <p className="text-slate-400 text-sm leading-relaxed">
                Asynchronous PDF extraction, clean token parsing, and automated metadata identification powered by PyMuPDF.
              </p>
            </div>

            {/* Feature 2 */}
            <div className="p-6 bg-slate-900/40 border border-slate-900 hover:border-cyan-900/30 rounded-2xl hover:bg-slate-900/60 transition-all group">
              <div className="w-12 h-12 rounded-xl bg-cyan-600/10 border border-cyan-500/20 flex items-center justify-center mb-5 group-hover:bg-cyan-600/20 transition-all">
                <MessageSquare className="w-6 h-6 text-cyan-400" />
              </div>
              <h3 className="font-semibold text-lg mb-2 text-slate-200">Contextual RAG Chat</h3>
              <p className="text-slate-400 text-sm leading-relaxed">
                OpenAI text embeddings paired with Pinecone vector indices to deliver zero-leakage, context-grounded conversational answers.
              </p>
            </div>

            {/* Feature 3 */}
            <div className="p-6 bg-slate-900/40 border border-slate-900 hover:border-fuchsia-900/30 rounded-2xl hover:bg-slate-900/60 transition-all group">
              <div className="w-12 h-12 rounded-xl bg-fuchsia-600/10 border border-fuchsia-500/20 flex items-center justify-center mb-5 group-hover:bg-fuchsia-600/20 transition-all">
                <Sparkles className="w-6 h-6 text-fuchsia-400" />
              </div>
              <h3 className="font-semibold text-lg mb-2 text-slate-200">Multi-Agent Analyses</h3>
              <p className="text-slate-400 text-sm leading-relaxed">
                Independent AI agents coordinate to generate detailed literature reviews, spot methodological gaps, and propose related study recommendations.
              </p>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-900/80 bg-slate-950 py-8">
        <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <div>© {new Date().getFullYear()} ResearchMind AI. All rights reserved.</div>
          <div className="flex gap-6">
            <a href="#" className="hover:text-slate-400">Privacy Policy</a>
            <a href="#" className="hover:text-slate-400">Terms of Service</a>
            <a href="#" className="hover:text-slate-400">API Documentation</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
