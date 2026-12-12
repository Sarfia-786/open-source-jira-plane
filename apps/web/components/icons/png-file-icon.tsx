import React from "react";
// image
import PngFileIcon from "/attachment/png-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const PngIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={PngFileIcon} height={height} width={width} alt="PngFileIcon" />
);
