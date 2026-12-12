import React from "react";
// image
import JpgFileIcon from "/attachment/jpg-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const JpgIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={JpgFileIcon} height={height} width={width} alt="JpgFileIcon" />
);
