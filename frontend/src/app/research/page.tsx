"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useAuth, UserButton } from "@clerk/nextjs";
import { ArrowLeft, Brain, Loader2, Search, Sparkles } from "lucide-react";

interface Paper {
  id: string;
  filename: string;
  title: string | null;
}

interface ResearchSource {
  paper_id: string;
  title: string | null;
  filename: string;
  chunk_id: number | null;
  text: string;
  score: number;
}

interface SearchResponse {
  results: ResearchSource[];
}

interface AnswerResponse {
  response: string;
  sources: ResearchSource[];
}

export default function ResearchWorkspace() {
  const { getToken, isLoaded, userId } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [selectedPaperIds, setSelectedPaperIds] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<ResearchSource[]>([]);
  const [answer, setAnswer] = useState<AnswerResponse | null>(null);
  const [loadingPapers, setLoadingPapers] = useState(true);
  const [operation, setOperation] = useState<"search" | "ask" | "compare" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [emptySearch, setEmptySearch] = useState(false);

  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  useEffect(() => {
    if (!isLoaded || !userId) return;

    let active = true;
    const loadPapers = async () => {
      try {
        const token = await getToken();
        if (!token) throw new Error("Please sign in again.");
        const response = await fetch(`${apiBaseUrl}/api/v1/papers/`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) throw new Error("Could not load your papers.");
        const data = (await response.json()) as Paper[];
        if (active) setPapers(data);
      } catch {
        if (active) setError("Could not load your papers. Please try again.");
      } finally {
        if (active) setLoadingPapers(false);
      }
    };

    void loadPapers();
    return () => {
      active = false;
    };
  }, [isLoaded, userId, getToken, apiBaseUrl]);

  const postRequest = useCallback(async <T,>(path: string, body: object): Promise<T> => {
    const token = await getToken();
    if (!token) throw new Error("Please sign in again.");
    const response = await fetch(`${apiBaseUrl}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error("The research service is unavailable. Please try again.");
    return (await response.json()) as T;
  }, [getToken, apiBaseUrl]);

  const togglePaper = (paperId: string) => {
    setSelectedPaperIds((current) => {
      if (current.includes(paperId)) return current.filter((id) => id !== paperId);
      if (current.length >= 20) return current;
      return [...current, paperId];
    });
    setSearchResults([]);
    setAnswer(null);
    setEmptySearch(false);
    setError(null);
  };

  const runSearch = async () => {
    setOperation("search");
    setError(null);
    setSearchResults([]);
    setAnswer(null);
    setEmptySearch(false);
    try {
      const result = await postRequest<SearchResponse>("/api/v1/papers/search", {
        query,
        paper_ids: selectedPaperIds,
      });
      setSearchResults(result.results);
      setEmptySearch(result.results.length === 0);
    } catch (requestError: unknown) {
      setError(requestError instanceof Error ? requestError.message : "Search failed.");
    } finally {
      setOperation(null);
    }
  };

  const askSelectedPapers = async () => {
    setOperation("ask");
    setError(null);
    setSearchResults([]);
    setAnswer(null);
    setEmptySearch(false);
    try {
      setAnswer(await postRequest<AnswerResponse>("/api/v1/agents/ask", {
        query,
        paper_ids: selectedPaperIds,
      }));
    } catch (requestError: unknown) {
      setError(requestError instanceof Error ? requestError.message : "Question answering failed.");
    } finally {
      setOperation(null);
    }
  };

  const compareSelectedPapers = async () => {
    setOperation("compare");
    setError(null);
    setSearchResults([]);
    setAnswer(null);
    setEmptySearch(false);
    try {
      setAnswer(await postRequest<AnswerResponse>("/api/v1/agents/compare", {
        paper_ids: selectedPaperIds,
      }));
    } catch (requestError: unknown) {
      setError(requestError instanceof Error ? requestError.message : "Comparison failed.");
    } finally {
      setOperation(null);
    }
  };

  const canSearchOrAsk = selectedPaperIds.length > 0 && query.trim().length > 0 && operation === null;
  const canCompare = selectedPaperIds.length >= 2 && selectedPaperIds.length <= 5 && operation === null;

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-30 border-b border-slate-900 bg-slate-950/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 w-full max-w-7xl items-center justify-between px-6">
          <div className="flex items-center gap-4">
            <Link href="/dashboard" className="flex items-center gap-2 text-sm text-slate-400 hover:text-slate-200">
              <ArrowLeft className="h-4 w-4" /> Library
            </Link>
            <h1 className="flex items-center gap-2 font-semibold text-slate-200">
              <Brain className="h-5 w-5 text-violet-400" /> Research tools
            </h1>
          </div>
          <UserButton />
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-7xl flex-1 gap-6 px-6 py-8 lg:grid-cols-[320px_1fr]">
        <section className="rounded-2xl border border-slate-900 bg-slate-900/30 p-5">
          <h2 className="mb-1 font-semibold">Select papers</h2>
          <p className="mb-4 text-xs leading-relaxed text-slate-500">
            Choose up to 20 papers for search and questions, or 2–5 for comparison.
          </p>
          {loadingPapers ? (
            <div className="flex items-center gap-2 py-6 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading papers...
            </div>
          ) : papers.length === 0 ? (
            <p className="py-6 text-sm text-slate-500">Upload papers to start researching.</p>
          ) : (
            <ul className="max-h-[60vh] space-y-2 overflow-y-auto">
              {papers.map((paper) => {
                const checked = selectedPaperIds.includes(paper.id);
                const disabled = !checked && selectedPaperIds.length >= 20;
                return (
                  <li key={paper.id}>
                    <label className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 text-sm ${
                      checked ? "border-violet-700/60 bg-violet-950/20" : "border-slate-800 bg-slate-950/40"
                    } ${disabled ? "cursor-not-allowed opacity-50" : ""}`}>
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={disabled}
                        onChange={() => togglePaper(paper.id)}
                        aria-label={`Select ${paper.title || paper.filename}`}
                        className="mt-0.5 accent-violet-500"
                      />
                      <span className="min-w-0">
                        <span className="block truncate text-slate-200">{paper.title || paper.filename}</span>
                        <span className="block truncate text-xs text-slate-500">{paper.filename}</span>
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          )}
          <p className="mt-3 text-xs text-slate-500" aria-live="polite">
            {selectedPaperIds.length} selected
          </p>
        </section>

        <section className="rounded-2xl border border-slate-900 bg-slate-900/20 p-5 md:p-7">
          <div className="mb-6 flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-violet-400" />
            <h2 className="text-lg font-semibold">Explore your selected papers</h2>
          </div>
          <label htmlFor="research-query" className="mb-2 block text-sm text-slate-300">
            Search terms or research question
          </label>
          <textarea
            id="research-query"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            maxLength={1000}
            rows={3}
            placeholder="For example: What methods were used to evaluate model reliability?"
            className="w-full resize-y rounded-xl border border-slate-800 bg-slate-950 px-4 py-3 text-sm text-slate-100 placeholder:text-slate-600 focus:border-violet-500 focus:outline-none"
          />
          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={runSearch}
              disabled={!canSearchOrAsk}
              className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {operation === "search" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Search passages
            </button>
            <button
              type="button"
              onClick={askSelectedPapers}
              disabled={!canSearchOrAsk}
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 hover:border-cyan-700 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {operation === "ask" ? "Answering..." : "Ask selected papers"}
            </button>
            <button
              type="button"
              onClick={compareSelectedPapers}
              disabled={!canCompare}
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 hover:border-fuchsia-700 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {operation === "compare" ? "Comparing..." : "Compare papers"}
            </button>
          </div>

          {error && <p role="alert" className="mt-5 rounded-lg border border-red-900/50 bg-red-950/20 p-3 text-sm text-red-300">{error}</p>}

          {searchResults.length > 0 && (
            <div className="mt-8 space-y-3">
              <h3 className="font-semibold text-slate-200">Matching passages</h3>
              {searchResults.map((source, index) => (
                <article key={`${source.paper_id}-${source.chunk_id}-${index}`} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                  <p className="mb-2 text-xs text-violet-300">
                    {source.title || source.filename} · passage {source.chunk_id ?? "—"} · {Math.round(source.score * 100)}%
                  </p>
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-300">{source.text}</p>
                </article>
              ))}
            </div>
          )}

          {answer && (
            <article className="mt-8 rounded-xl border border-slate-800 bg-slate-950/60 p-5">
              <h3 className="mb-3 font-semibold text-slate-200">Research response</h3>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-300">{answer.response}</p>
              {answer.sources.length > 0 && (
                <div className="mt-5 border-t border-slate-800 pt-4">
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Source passages</h4>
                  <ul className="space-y-2">
                    {answer.sources.map((source, index) => (
                      <li key={`${source.paper_id}-${source.chunk_id}-${index}`} className="text-xs text-slate-400">
                        {source.title || source.filename} · passage {source.chunk_id ?? "—"} — {source.text}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </article>
          )}

          {!error && searchResults.length === 0 && !answer && (
            <div className="mt-8 rounded-xl border border-dashed border-slate-800 p-8 text-center text-sm text-slate-500">
              {emptySearch
                ? "No matching passages were found in the selected papers."
                : "Select papers and choose a research action to see results here."}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
