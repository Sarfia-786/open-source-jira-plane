import React from "react";
// image
import SheetFileIcon from "/attachment/excel-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const SheetIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={SheetFileIcon} height={height} width={width} alt="SheetFileIcon" />
);
