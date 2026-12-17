import React from "react";
// image
import HtmlFileIcon from "/attachment/html-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const HtmlIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={HtmlFileIcon} height={height} width={width} alt="HtmlFileIcon" />
);
