import type { AnchorHTMLAttributes } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import PaperWorkspace from "../src/app/paper/[id]/page";

const { getToken, push } = vi.hoisted(() => ({
  getToken: vi.fn<() => Promise<string | null>>(),
  push: vi.fn(),
}));

vi.mock("@clerk/nextjs", () => ({
  useAuth: () => ({ getToken, isLoaded: true, userId: "user_test" }),
  UserButton: () => null,
}));

vi.mock("next/link", () => ({
  default: ({
    children,
    ...props
  }: AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props}>{children}</a>,
}));

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "paper-1" }),
  useRouter: () => ({ push }),
}));

describe("paper workspace research tools", () => {
  const fetchMock = vi.fn<typeof fetch>();
  const paper = {
    id: "paper-1",
    filename: "methods.pdf",
    s3_url: "",
    title: "Methods paper",
    abstract: "",
    word_count: 1200,
  };
  const analysis = {
    summary: "Methods summary",
    research_gaps: "Research gaps",
    literature_review: "Literature review",
    recommendations: [],
  };

  beforeEach(() => {
    getToken.mockResolvedValue("test-session-token");
    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/papers/paper-1")) {
        return Response.json(paper);
      }
      if (url.endsWith("/api/v1/chats/paper/paper-1")) {
        return Response.json([{ id: "chat-1", messages: [] }]);
      }
      if (url.endsWith("/api/v1/agents/analysis/paper-1")) {
        return Response.json(analysis);
      }
      if (url.endsWith("/api/v1/papers/paper-1/citations")) {
        return Response.json({
          style: "apa",
          citations: [{
            raw_reference: "Smith, A. 2024. Research methods.",
            formatted_citation: "Smith, A. (2024). Research methods.",
          }],
        });
      }
      if (url.endsWith("/api/v1/papers/paper-1/export")) {
        return new Response("# Methods summary", {
          status: 200,
          headers: { "Content-Type": "text/markdown" },
        });
      }
      throw new Error(`Unexpected request: ${url} ${init?.method || "GET"}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
      configurable: true,
      value: vi.fn(),
    });
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    Reflect.deleteProperty(HTMLElement.prototype, "scrollIntoView");
    vi.clearAllMocks();
  });

  it("extracts and formats citations using the selected style", async () => {
    render(<PaperWorkspace />);
    await screen.findByText("Methods summary");
    fireEvent.change(screen.getByLabelText("Citation style"), {
      target: { value: "ieee" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Extract and format" }));

    expect(await screen.findByText("Smith, A. (2024). Research methods.")).toBeTruthy();
    const request = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/api/v1/papers/paper-1/citations"),
    );
    expect(request?.[1]?.method).toBe("POST");
    expect(request?.[1]?.headers).toEqual({
      "Content-Type": "application/json",
      Authorization: "Bearer test-session-token",
    });
    expect(request?.[1]?.body).toBe(JSON.stringify({ style: "ieee" }));
  });

  it("requests authenticated Markdown analysis export", async () => {
    const createObjectURL = vi.fn(() => "blob:analysis");
    const revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    vi.stubGlobal("URL", { ...URL, createObjectURL, revokeObjectURL });
    render(<PaperWorkspace />);
    await screen.findByText("Methods summary");
    fireEvent.click(screen.getByRole("button", { name: "Export analysis" }));

    await waitFor(() => {
      expect(fetchMock.mock.calls.some(([url]) =>
        String(url).endsWith("/api/v1/papers/paper-1/export"),
      )).toBe(true);
    });
    const request = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/api/v1/papers/paper-1/export"),
    );
    expect(request?.[1]?.headers).toEqual({
      Authorization: "Bearer test-session-token",
    });
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:analysis");
  });
});
