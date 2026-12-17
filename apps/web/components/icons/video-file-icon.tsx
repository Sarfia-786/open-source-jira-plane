import React from "react";
// image
import VideoFileIcon from "/attachment/video-icon.png?url";
// type
import type { ImageIconPros } from "./types";

export const VideoIcon: React.FC<ImageIconPros> = ({ width, height }) => (
  <img src={VideoFileIcon} height={height} width={width} alt="VideoFileIcon" />
);
