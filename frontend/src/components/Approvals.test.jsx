import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import Approvals from "./Approvals.jsx";

const APPROVALS = [
  { id: "a1", reference_type: "proposal", company_name: "Wakefit", sla_hours: 4, vertical: "marketing", summary: "Proposal for Wakefit", status: "pending" },
  { id: "a2", reference_type: "communication_draft", company_name: "Surya", sla_hours: 2, vertical: "branding", summary: "Email for Surya", status: "pending" },
  { id: "a3", reference_type: "whatsapp_draft", company_name: "Priya's Bakery", sla_hours: 1, vertical: "marketing", summary: "WhatsApp: Thanks!", status: "pending" },
];

describe("Approvals", () => {
  it("shows a WhatsApp tab with the correct pending count", () => {
    render(<Approvals approvals={APPROVALS} onApprove={() => {}} onReject={() => {}} />);
    const whatsappTab = screen.getByRole("button", { name: /WhatsApp/i });
    expect(whatsappTab).toHaveTextContent("1");
  });

  it("switching to the WhatsApp tab shows only whatsapp_draft items", () => {
    render(<Approvals approvals={APPROVALS} onApprove={() => {}} onReject={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /WhatsApp/i }));
    expect(screen.getByText("Priya's Bakery")).toBeInTheDocument();
    expect(screen.queryByText("Wakefit")).not.toBeInTheDocument();
  });

  it("calls onApprove with the correct approval id", () => {
    const onApprove = vi.fn();
    render(<Approvals approvals={APPROVALS} onApprove={onApprove} onReject={() => {}} />);
    fireEvent.click(screen.getAllByText("Approve")[0]);
    expect(onApprove).toHaveBeenCalledWith("a1");
  });

  it("calls onReject with the correct approval id", () => {
    const onReject = vi.fn();
    render(<Approvals approvals={APPROVALS} onApprove={() => {}} onReject={onReject} />);
    fireEvent.click(screen.getAllByText("Reject")[0]);
    expect(onReject).toHaveBeenCalledWith("a1");
  });

  it("shows an empty state when a tab has no pending items", () => {
    render(<Approvals approvals={[]} onApprove={() => {}} onReject={() => {}} />);
    expect(screen.getByText(/No pending proposals/)).toBeInTheDocument();
  });
});
