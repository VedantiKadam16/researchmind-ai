import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { ClerkProvider } from "@clerk/nextjs";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ResearchMind AI - SaaS Platform for Research Analysis",
  description: "Upload your research PDFs, chat with them using RAG, and get multi-agent research analysis.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // Check if Clerk publishable key is configured
  const clerkKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;

  if (!clerkKey) {
    // If not configured, we render a clean page indicating it's required, or render children with dev auth banner
    return (
      <html lang="en" className="h-full bg-slate-950 text-white">
        <body className="h-full flex flex-col items-center justify-center p-6 text-center">
          <div className="max-w-md p-8 bg-slate-900 border border-violet-900/40 rounded-2xl shadow-xl">
            <h1 className="text-2xl font-bold mb-4 bg-gradient-to-r from-violet-400 to-cyan-400 bg-clip-text text-transparent">
              Configuration Required
            </h1>
            <p className="text-slate-400 mb-6 text-sm">
              Clerk authentication is not configured. Please add 
              <code className="mx-1 px-1.5 py-0.5 bg-slate-800 text-violet-300 rounded">NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY</code> 
              to your <code className="px-1.5 py-0.5 bg-slate-800 text-violet-300 rounded">.env.local</code> file and restart the server.
            </p>
            <div className="text-xs text-slate-500 border-t border-slate-800 pt-4">
              You can find your keys at <a href="https://clerk.com" target="_blank" rel="noreferrer" className="text-violet-400 hover:underline">clerk.com</a>
            </div>
          </div>
        </body>
      </html>
    );
  }

  return (
    <ClerkProvider publishableKey={clerkKey}>
      <html
        lang="en"
        className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
      >
        <body className="min-h-full flex flex-col bg-slate-950 text-slate-100">{children}</body>
      </html>
    </ClerkProvider>
  );
}
