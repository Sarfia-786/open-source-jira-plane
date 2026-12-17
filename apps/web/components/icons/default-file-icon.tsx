import React from "react";
// image
import DefaultFileIcon from "/attachment/default-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const DefaultIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={DefaultFileIcon} height={height} width={width} alt="DefaultFileIcon" />
);
