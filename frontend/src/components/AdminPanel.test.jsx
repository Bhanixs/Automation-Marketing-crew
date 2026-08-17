import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import AdminPanel from "./AdminPanel.jsx";
import * as api from "../api.js";

vi.mock("../api.js");

const PRICING_ITEM = {
  key: "growth", vertical: "marketing", name: "Growth", is_recurring_monthly: false,
  price_min_inr: 25000, price_max_inr: 25000, deliverables: ["SEO", "Social"],
};

describe("AdminPanel — Pricing save/revert (Phase 3 config-override flow)", () => {
  it("saving an edited price calls updateAdminPricing with the new value and reloads", async () => {
    api.getAdminPricing.mockResolvedValue({ items: [PRICING_ITEM] });
    api.updateAdminPricing.mockResolvedValue({});
    const toast = vi.fn();

    render(<AdminPanel onClose={() => {}} toast={toast} />);
    await screen.findByText("Growth");

    fireEvent.click(screen.getByText("Edit"));
    const priceInput = screen.getByPlaceholderText("Min price (INR)");
    fireEvent.change(priceInput, { target: { value: "32000" } });
    fireEvent.click(screen.getByText("Save"));

    await waitFor(() => {
      expect(api.updateAdminPricing).toHaveBeenCalledWith(
        "growth",
        expect.objectContaining({ price_min_inr: 32000 }),
      );
    });
    expect(toast).toHaveBeenCalledWith(expect.stringMatching(/live immediately/), "ok");
    // Reload after save — getAdminPricing called once on mount, once after save.
    expect(api.getAdminPricing).toHaveBeenCalledTimes(2);
  });

  it("reverting a price calls revertAdminPricing for the correct key", async () => {
    api.getAdminPricing.mockResolvedValue({ items: [PRICING_ITEM] });
    api.revertAdminPricing.mockResolvedValue({});
    const toast = vi.fn();

    render(<AdminPanel onClose={() => {}} toast={toast} />);
    await screen.findByText("Growth");

    fireEvent.click(screen.getByText("Revert"));

    await waitFor(() => {
      expect(api.revertAdminPricing).toHaveBeenCalledWith("growth");
    });
    expect(toast).toHaveBeenCalledWith(expect.stringMatching(/Reverted/), "ok");
  });

  it("a failed save surfaces the error via toast instead of throwing", async () => {
    api.getAdminPricing.mockResolvedValue({ items: [PRICING_ITEM] });
    api.updateAdminPricing.mockRejectedValue(new Error("Price out of range"));
    const toast = vi.fn();

    render(<AdminPanel onClose={() => {}} toast={toast} />);
    await screen.findByText("Growth");

    fireEvent.click(screen.getByText("Edit"));
    fireEvent.click(screen.getByText("Save"));

    await waitFor(() => {
      expect(toast).toHaveBeenCalledWith("Price out of range", "err");
    });
  });
});
