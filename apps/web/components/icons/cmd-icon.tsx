import React from "react";
// image
import CMDIcon from "/mac-command.svg?url";
// type
import type { ImageIconPros } from "./types";

export const MacCommandIcon: React.FC<ImageIconPros> = ({ width = 14, height = 14 }) => (
  <img src={CMDIcon} height={height} width={width} alt="CMDIcon" />
);

export default MacCommandIcon;
