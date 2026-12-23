import React from "react";
import axios from "axios";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import App, { formatCountdown } from "./App";

jest.mock("axios", () => ({
  create: jest.fn(() => ({
    get: jest.fn(),
    post: jest.fn(),
    patch: jest.fn(),
  })),
}));

const api = axios.create.mock.results[0].value;

const historyResponse = {
  summary: {
    total_sessions: 1,
    completed_sessions: 0,
    completion_ratio: 0,
    total_focused_seconds: 120,
    total_paused_seconds: 60,
    total_pauses: 2,
  },
  sessions: [{
    id: 1,
    title: "Focus session",
    goal: "Finish a test",
    scheduled_duration: 25,
    status: "active",
    created_at: "2026-12-22T10:40:00+00:00",
    start_time: "2026-12-22T10:40:00+00:00",
    end_time: null,
    interruptions: [{ id: 1, reason: "Call" }, { id: 2, reason: "Chat" }],
    focused_seconds: 120,
    paused_seconds: 60,
    pause_count: 2,
    focus_snapshot_at: "2026-12-22T10:42:35+00:00",
  }],
};

describe("formatCountdown", () => {
  const originalTimeZone = process.env.TZ;

  beforeAll(() => {
    process.env.TZ = "Asia/Kolkata";
  });

  afterAll(() => {
    if (originalTimeZone === undefined) {
      delete process.env.TZ;
    } else {
      process.env.TZ = originalTimeZone;
    }
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  beforeEach(() => {
    api.get.mockReset().mockResolvedValue({ data: historyResponse });
    api.post.mockReset().mockResolvedValue({ data: {} });
    api.patch.mockReset();
  });

  it("treats timezone-less backend timestamps as UTC", () => {
    const now = Date.UTC(2026, 11, 22, 10, 42, 35);
    expect(formatCountdown(25, 0, "2026-12-22T10:42:35", now)).toBe("25:00");
  });

  it("subtracts backend focused time and ticks locally", () => {
    const snapshot = "2026-12-22T10:42:35+00:00";
    const now = Date.UTC(2026, 11, 22, 10, 42, 35);

    expect(formatCountdown(25, 60, snapshot, now)).toBe("24:00");
    expect(formatCountdown(25, 60, snapshot, now + 1000)).toBe("23:59");
  });

  it("renders history stats and interruption reasons", async () => {
    render(<App />);

    expect(await screen.findByText("2m 0s")).toBeTruthy();
    expect(screen.getByText(/Call, Chat/).textContent).toContain("Call, Chat");
    expect(screen.getByText(/2m 0s focused/).textContent).toContain("2m 0s focused");
  });

  it("shows backend action errors on the page", async () => {
    api.patch.mockRejectedValue({
      response: { data: { detail: "Pause reason cannot be blank" } },
    });
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: "Pause" }));

    expect((await screen.findByRole("alert")).textContent).toContain("Pause reason cannot be blank");
  });

  it("requires a goal and uses concise Start and Resume labels", async () => {
    api.get.mockResolvedValueOnce({
      data: {
        ...historyResponse,
        sessions: [{ ...historyResponse.sessions[0], status: "scheduled" }],
      },
    });
    const scheduledView = render(<App />);

    const goalInput = await screen.findByLabelText("Goal");
    expect(goalInput.required).toBe(true);
    expect(screen.queryByText("Optional")).toBeNull();
    expect(screen.queryByText("+")).toBeNull();
    expect(screen.getByRole("button", { name: "Schedule session" }).className).toContain("schedule-button");
    expect(await screen.findByRole("button", { name: "Start" })).toBeTruthy();

    scheduledView.unmount();
    api.get.mockResolvedValueOnce({
      data: {
        ...historyResponse,
        sessions: [{ ...historyResponse.sessions[0], status: "paused" }],
      },
    });
    render(<App />);

    expect(await screen.findByRole("button", { name: "Resume" })).toBeTruthy();
  });

  it("sends the API field scheduled_duration when scheduling", async () => {
    api.get.mockResolvedValue({ data: { ...historyResponse, sessions: [] } });
    render(<App />);

    fireEvent.change(screen.getByLabelText("Session title"), { target: { value: "Read" } });
    fireEvent.change(screen.getByLabelText("Goal"), { target: { value: "Finish chapter one" } });
    fireEvent.change(screen.getByRole("spinbutton"), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "Schedule session" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/", {
        title: "Read",
        goal: "Finish chapter one",
        scheduled_duration: 30,
      });
    });
  });
});
