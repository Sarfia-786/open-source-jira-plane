import React from "react";
// image
import PDFFileIcon from "/attachment/pdf-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const PdfIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={PDFFileIcon} height={height} width={width} alt="PDFFileIcon" />
);
