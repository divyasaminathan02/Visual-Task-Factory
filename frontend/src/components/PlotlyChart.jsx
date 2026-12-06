import React from "react";
import Plotly from "plotly.js-dist-min";
import createPlotlyComponent from "react-plotly.js/factory";

const Plot = createPlotlyComponent(Plotly);

const BASE_LAYOUT = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "#14171D",
  font: {
    family: "Inter, system-ui, sans-serif",
    color: "#D1D5DB",
    size: 12,
  },
  margin: { l: 55, r: 20, t: 36, b: 60 },
  xaxis: { gridcolor: "#262A34", zerolinecolor: "#343946" },
  yaxis: { gridcolor: "#262A34", zerolinecolor: "#343946" },
};

export default function PlotlyChart({ data, layout = {}, style = { width: "100%", height: "340px" } }) {
  const mergedLayout = {
    ...BASE_LAYOUT,
    ...layout,
    xaxis: { ...BASE_LAYOUT.xaxis, ...(layout.xaxis || {}) },
    yaxis: { ...BASE_LAYOUT.yaxis, ...(layout.yaxis || {}) },
  };

  return (
    <Plot
      data={data}
      layout={mergedLayout}
      config={{ responsive: true, displaylogo: false }}
      useResizeHandler
      style={style}
    />
  );
}
