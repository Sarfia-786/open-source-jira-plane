import React from "react";
// image
import ImgFileIcon from "/attachment/img-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const ImgIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={ImgFileIcon} height={height} width={width} alt="ImgFileIcon" />
);
