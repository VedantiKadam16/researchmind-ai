import type { AnchorHTMLAttributes } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Dashboard from "../src/app/dashboard/page";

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

describe("dashboard", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    getToken.mockResolvedValue("test-session-token");
    fetchMock.mockResolvedValue(
      new Response("[]", {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("loads the user's paper list with the Clerk bearer token", async () => {
    render(<Dashboard />);

    await waitFor(() => {
      expect(screen.getByText("Your Library is Empty")).toBeTruthy();
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/papers/",
      { headers: { Authorization: "Bearer test-session-token" } },
    );
  });

  it("rejects non-PDF files before sending an upload request", async () => {
    render(<Dashboard />);
    await waitFor(() => {
      expect(screen.getByText("Your Library is Empty")).toBeTruthy();
    });
    fetchMock.mockClear();

    fireEvent.change(screen.getByLabelText(/Select PDF File/), {
      target: { files: [new File(["not a PDF"], "notes.txt", { type: "text/plain" })] },
    });

    expect(screen.getByText("Please drop/select a valid PDF document.")).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects oversized PDFs before sending an upload request", async () => {
    render(<Dashboard />);
    await screen.findByText("Your Library is Empty");
    fetchMock.mockClear();
    const file = new File(["pdf"], "large.pdf", { type: "application/pdf" });
    Object.defineProperty(file, "size", { value: 25 * 1024 * 1024 + 1 });

    fireEvent.change(screen.getByLabelText(/Select PDF File/), {
      target: { files: [file] },
    });

    expect(screen.getByText("PDF files must be 25 MiB or smaller.")).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("does not display raw backend details after an upload failure", async () => {
    render(<Dashboard />);
    await screen.findByText("Your Library is Empty");
    fetchMock.mockImplementation(async (_input, init) => {
      if (init?.method === "POST") {
        return Response.json({ detail: "private upstream diagnostic" }, { status: 500 });
      }
      return Response.json([]);
    });

    fireEvent.change(screen.getByLabelText(/Select PDF File/), {
      target: { files: [new File(["%PDF-1.7"], "paper.pdf", { type: "application/pdf" })] },
    });

    expect(await screen.findByText("Upload failed. Please try again.")).toBeTruthy();
    expect(screen.queryByText("private upstream diagnostic")).toBeNull();
  });
});
