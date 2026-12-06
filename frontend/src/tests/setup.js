import "@testing-library/jest-dom";
import React from "react";
import { vi } from "vitest";

vi.mock("plotly.js-dist-min", () => ({ default: {} }));

// Mock react-plotly.js in jsdom so tests don't require WebGL/Canvas
vi.mock("react-plotly.js/factory", () => ({
  default: () =>
    function MockPlot({ data }) {
      return React.createElement("div", {
        "data-testid": "plotly-chart",
        "data-traces": data?.length || 0,
      });
    },
}));
