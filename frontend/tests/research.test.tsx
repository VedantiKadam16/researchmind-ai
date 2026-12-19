import type { AnchorHTMLAttributes } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ResearchWorkspace from "../src/app/research/page";

const { getToken } = vi.hoisted(() => ({
  getToken: vi.fn<() => Promise<string | null>>(),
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

describe("research workspace", () => {
  const fetchMock = vi.fn<typeof fetch>();
  const papers = [
    { id: "paper-1", filename: "methods.pdf", title: "Methods paper" },
  ];

  beforeEach(() => {
    getToken.mockResolvedValue("test-session-token");
    fetchMock.mockImplementation(async (input, init) => {
      if (String(input).endsWith("/api/v1/papers/")) {
        return new Response(JSON.stringify(papers), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (String(input).endsWith("/api/v1/papers/search")) {
        return new Response(JSON.stringify({
          results: [{
            paper_id: "paper-1",
            title: "Methods paper",
            filename: "methods.pdf",
            chunk_id: 3,
            text: "The study used a randomized trial.",
            score: 0.9,
          }],
        }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      throw new Error(`Unexpected request: ${String(input)} ${init?.method || "GET"}`);
    });
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("searches only the selected paper with the authenticated request", async () => {
    render(<ResearchWorkspace />);
    fireEvent.click(await screen.findByLabelText("Select Methods paper"));
    fireEvent.change(screen.getByLabelText("Search terms or research question"), {
      target: { value: "randomized trial design" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search passages" }));

    await waitFor(() => {
      expect(screen.getByText("Matching passages")).toBeTruthy();
      expect(screen.getByText("The study used a randomized trial.")).toBeTruthy();
    });

    const searchRequest = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith("/api/v1/papers/search"),
    );
    expect(searchRequest?.[1]?.headers).toEqual({
      "Content-Type": "application/json",
      Authorization: "Bearer test-session-token",
    });
    expect(searchRequest?.[1]?.body).toBe(JSON.stringify({
      query: "randomized trial design",
      paper_ids: ["paper-1"],
    }));
  });

  it("keeps search unavailable until a paper and query are selected", async () => {
    render(<ResearchWorkspace />);
    await screen.findByLabelText("Select Methods paper");

    expect(screen.getByRole("button", { name: "Search passages" })).toHaveProperty("disabled", true);
    expect(screen.getByRole("button", { name: "Ask selected papers" })).toHaveProperty("disabled", true);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
