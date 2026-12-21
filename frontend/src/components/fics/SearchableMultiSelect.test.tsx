import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SearchableMultiSelect } from "./SearchableMultiSelect";

const OPTIONS = [
  { id: 1, name: "Fantasy", count: 10 },
  { id: 2, name: "Romance", count: 5 },
  { id: 3, name: "Sci-Fi", count: 3 },
];

describe("SearchableMultiSelect", () => {
  it("renders with the label when nothing is selected", () => {
    render(
      <SearchableMultiSelect
        label="Select genres..."
        options={OPTIONS}
        selected={[]}
        onChange={vi.fn()}
      />
    );

    expect(screen.getByText("Select genres...")).toBeInTheDocument();
  });

  it("shows selected count when items are selected", () => {
    render(
      <SearchableMultiSelect
        label="Select genres..."
        options={OPTIONS}
        selected={[1, 2]}
        onChange={vi.fn()}
      />
    );

    expect(screen.getByText("2 selected")).toBeInTheDocument();
  });

  it("renders selected item tags", () => {
    render(
      <SearchableMultiSelect
        label="Select genres..."
        options={OPTIONS}
        selected={[1, 3]}
        onChange={vi.fn()}
      />
    );

    expect(screen.getByText("Fantasy")).toBeInTheDocument();
    expect(screen.getByText("Sci-Fi")).toBeInTheDocument();
  });
});
