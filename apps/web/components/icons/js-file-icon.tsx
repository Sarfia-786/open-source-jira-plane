import React from "react";
// image
import JsFileIcon from "/attachment/js-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const JavaScriptIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={JsFileIcon} height={height} width={width} alt="JsFileIcon" />
);
