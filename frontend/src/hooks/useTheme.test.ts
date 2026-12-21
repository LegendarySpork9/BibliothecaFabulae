import { describe, expect, it } from "vitest";

import { useTheme } from "./useTheme";

describe("useTheme", () => {
  it("exports useTheme as a function", () => {
    expect(typeof useTheme).toBe("function");
  });
});
