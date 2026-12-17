import React from "react";
// image
import FigmaFileIcon from "/attachment/figma-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const FigmaIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={FigmaFileIcon} height={height} width={width} alt="FigmaFileIcon" />
);
