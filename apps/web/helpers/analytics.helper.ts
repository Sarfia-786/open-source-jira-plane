import type { IAnalyticsBucket, IAnalyticsParams, IAnalyticsResponse } from "@plane/types";
import { ANALYTICS_X_AXIS_VALUES, ANALYTICS_Y_AXIS_VALUES } from "constants/analytics";

const palette = ["#4F70E2", "#089981", "#DE8531", "#9663CF", "#CE5578", "#179CC1", "#829941", "#BD6251"];
const priorityColors: Record<string, string> = {
  urgent: "#DC4747",
  high: "#F38B31",
  medium: "#D9AA25",
  low: "#4F70E2",
  none: "#8894A7",
};

function withColor(bucket: IAnalyticsBucket, index: number) {
  const color =
    bucket.color && /^#[\da-f]{6}$/i.test(bucket.color)
      ? bucket.color
      : priorityColors[bucket.key] ?? palette[index % palette.length];
  return { ...bucket, color };
}

export function prepareAnalyticsData(analytics: IAnalyticsResponse, params: IAnalyticsParams) {
  const measure = params.y_axis === "issue_count" ? "count" : "estimate";
  const measureLabel = ANALYTICS_Y_AXIS_VALUES.find(({ value }) => value === params.y_axis)!.label;
  const dimensionLabel = ANALYTICS_X_AXIS_VALUES.find(({ value }) => value === params.x_axis)!.label;
  const groupLabel = ANALYTICS_X_AXIS_VALUES.find(({ value }) => value === params.segment)?.label;
  const series = analytics.groups.length
    ? analytics.groups.map(withColor)
    : [{ key: measure, label: measureLabel, color: palette[0] }];

  // Keep API order and IDs. Display names may repeat across projects, and
  // integer-like object keys do not necessarily preserve the axis ordering.
  const rows = analytics.dimensions.map(withColor).map((dimension) => {
    const cells = new Map(
      analytics.distribution[dimension.key].map((cell) => [cell.segment ?? measure, cell[measure] ?? 0])
    );
    const values: Record<string, number> = Object.fromEntries(series.map(({ key }) => [key, cells.get(key) ?? 0]));
    return { ...dimension, values, total: analytics.totals[dimension.key] };
  });

  const multiple = ["assignees__id", "labels__id", "issue_module__module_id"];
  return {
    type: analytics.chart_type,
    rows,
    series,
    dimensionLabel,
    measureLabel,
    groupLabel,
    overlapping: multiple.includes(params.x_axis) || multiple.includes(params.segment ?? ""),
  };
}

export type AnalyticsChart = ReturnType<typeof prepareAnalyticsData>;

export function barData({ rows }: AnalyticsChart) {
  return rows.map((row) => ({ dimension: row.key, ...row.values }));
}

export function lineData({ rows, series }: AnalyticsChart) {
  return series.map(({ key, color }) => ({
    id: key,
    color,
    data: rows.map((row) => ({ x: row.key, y: row.values[key] })),
  }));
}

export function pieData({ rows }: AnalyticsChart, seriesKey: string) {
  return rows
    .filter((row) => row.values[seriesKey] > 0)
    .map((row) => ({
      id: row.key,
      label: row.label,
      color: row.color,
      value: row.values[seriesKey],
    }));
}
