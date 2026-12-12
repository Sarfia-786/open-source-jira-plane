import React from "react";
// image
import CssFileIcon from "/attachment/css-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const CssIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={CssFileIcon} height={height} width={width} alt="CssFileIcon" />
);
