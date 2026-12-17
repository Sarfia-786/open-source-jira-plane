import React from "react";
// image
import CSVFileIcon from "/attachment/csv-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const CsvIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={CSVFileIcon} height={height} width={width} alt="CSVFileIcon" />
);
