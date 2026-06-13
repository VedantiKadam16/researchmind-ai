import { SignUp } from "@clerk/nextjs";

export default function Page() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-6">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-extrabold bg-gradient-to-r from-violet-400 to-cyan-400 bg-clip-text text-transparent">
            ResearchMind AI
          </h1>
          <p className="mt-2 text-sm text-slate-400">
            Create an account to start your research journey
          </p>
        </div>
        <SignUp
          appearance={{
            elements: {
              formButtonPrimary: 
                "bg-violet-600 hover:bg-violet-700 text-sm normal-case",
              card: "bg-slate-900 border border-slate-800 text-white",
              headerTitle: "text-white",
              headerSubtitle: "text-slate-400",
              socialButtonsBlockButton: "bg-slate-800 border border-slate-700 text-white hover:bg-slate-700",
              formFieldLabel: "text-slate-300",
              formFieldInput: "bg-slate-950 border border-slate-800 text-white",
              footerActionLink: "text-violet-400 hover:text-violet-300"
            }
          }}
          routing="path"
          path="/sign-up"
        />
      </div>
    </div>
  );
}
