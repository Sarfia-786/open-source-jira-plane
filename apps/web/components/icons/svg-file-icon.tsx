import React from "react";
// image
import SvgFileIcon from "/attachment/svg-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const SvgIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={SvgFileIcon} height={height} width={width} alt="SvgFileIcon" />
);
