import { Margin } from "@nivo/core";
import { PartialTheme as Theme } from "@nivo/theming";

export type TGraph = {
  height?: string;
  width?: string;
  margin?: Partial<Margin>;
  theme?: Theme;
};
