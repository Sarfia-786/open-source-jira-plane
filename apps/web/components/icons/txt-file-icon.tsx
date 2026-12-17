import React from "react";
// image
import TxtFileIcon from "/attachment/txt-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const TxtIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={TxtFileIcon} height={height} width={width} alt="TxtFileIcon" />
);
