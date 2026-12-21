import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  CardSkeleton,
  ListSkeleton,
  GridSkeleton,
  TableSkeleton,
  DetailSkeleton,
} from "./LoadingSkeleton";

describe("LoadingSkeleton", () => {
  it("renders CardSkeleton with pulse elements", () => {
    const { container } = render(<CardSkeleton />);

    expect(container.querySelectorAll(".animate-pulse").length).toBeGreaterThan(0);
  });

  it("renders ListSkeleton with the requested number of rows", () => {
    const { container } = render(<ListSkeleton rows={3} />);

    const rows = container.querySelectorAll(".flex.items-center.justify-between");
    expect(rows.length).toBe(3);
  });

  it("renders GridSkeleton with the requested number of cards", () => {
    const { container } = render(<GridSkeleton cards={4} />);

    const grid = container.querySelector(".grid");
    expect(grid).toBeInTheDocument();
    expect(grid!.children.length).toBe(4);
  });
});
