import React from "react";
// image
import DocFileIcon from "/attachment/doc-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const DocIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={DocFileIcon} height={height} width={width} alt="DocFileIcon" />
);
