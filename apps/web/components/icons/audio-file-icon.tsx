import React from "react";
// image
import AudioFileIcon from "/attachment/audio-icon.png?url";

export type AudioIconProps = {
  width?: number;
  height?: number;
};

export const AudioIcon: React.FC<AudioIconProps> = ({ width, height }) => (
  <img src={AudioFileIcon} height={height} width={width} alt="AudioFileIcon" />
);
