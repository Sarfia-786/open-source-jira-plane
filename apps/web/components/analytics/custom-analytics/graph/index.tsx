import { BarGraph, LineGraph, PieGraph } from "components/ui";
import { AnalyticsChart, barData, lineData, pieData } from "helpers/analytics.helper";
import { CustomTooltip } from "./custom-tooltip";

type Props = {
  chart: AnalyticsChart;
  fullScreen: boolean;
};

export const AnalyticsGraph: React.FC<Props> = ({ chart, fullScreen }) => {
  const { rows, series, type, dimensionLabel, measureLabel, groupLabel } = chart;
  const dimensions = new Map(rows.map((row) => [row.key, row]));
  const groups = new Map(series.map((group) => [group.key, group]));
  const radial = type === "pie" || type === "donut";
  const height = fullScreen ? "340px" : "265px";
  const axisBottom = {
    tickSize: 0,
    tickPadding: 10,
    tickRotation: -30,
    format: (key: string | number) => {
      const label = dimensions.get(String(key))?.label ?? String(key);
      return label.length > 16 ? `${label.slice(0, 15)}…` : label;
    },
  };
  const caption = `${measureLabel} by ${dimensionLabel}${groupLabel ? ` grouped by ${groupLabel}` : ""}`;
  const legend = radial ? rows : series;
  return (
    <figure className="px-5 pb-4" data-chart-type={type} aria-label={caption}>
      <figcaption className="py-2 text-sm font-medium">{caption}</figcaption>
      {radial ? (
        <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 235px), 1fr))" }}>
          {series.map((group) => {
            const data = pieData(chart, group.key);
            return (
              <div key={group.key} className="min-w-0 rounded border border-custom-border-100 p-2">
                {groupLabel && <h4 className="break-words text-center text-xs font-medium">{group.label}</h4>}
                {data.length === 0 ? (
                  <p className="grid h-48 place-items-center text-xs text-custom-text-200">
                    No positive values to display.
                  </p>
                ) : (
                  <PieGraph
                    data={data}
                    height={groupLabel ? "235px" : height}
                    margin={{ top: 10, bottom: 10, left: 10, right: 10 }}
                    innerRadius={type === "donut" ? 0.62 : 0}
                    colors={({ data }) => data.color}
                    enableArcLinkLabels={false}
                    arcLabelsSkipAngle={15}
                    arcLabelsTextColor="#ffffff"
                    arcLabel="value"
                    animate={false}
                    tooltip={({ datum }) => (
                      <CustomTooltip
                        color={datum.color}
                        dimension={datum.data.label}
                        series={group.label}
                        value={datum.value}
                      />
                    )}
                  />
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <div
            style={{ minWidth: Math.max(280, rows.length * (type === "bar" ? Math.max(85, series.length * 14) : 85)) }}
          >
            {type === "bar" ? (
              <BarGraph
                data={barData(chart)}
                indexBy="dimension"
                keys={series.map(({ key }) => key)}
                groupMode="grouped"
                height={height}
                margin={{ top: 20, bottom: 78 }}
                padding={0.28}
                axisBottom={axisBottom}
                colors={({ id, indexValue }) =>
                  groupLabel ? groups.get(String(id))!.color : dimensions.get(String(indexValue))!.color
                }
                animate={false}
                tooltip={({ id, indexValue, value, color }) => (
                  <CustomTooltip
                    color={color}
                    dimension={dimensions.get(String(indexValue))!.label}
                    series={groups.get(String(id))!.label}
                    value={value}
                  />
                )}
              />
            ) : (
              <LineGraph
                data={lineData(chart)}
                height={height}
                margin={{ top: 20, bottom: 78 }}
                axisBottom={axisBottom}
                colors={series.map((group) => group.color)}
                xScale={{ type: "point" }}
                yScale={{ type: "linear", min: 0, max: "auto", stacked: false }}
                enableArea={type === "area"}
                areaOpacity={0.2}
                pointSize={8}
                useMesh
                animate={false}
                tooltip={({ point }) => (
                  <CustomTooltip
                    color={point.seriesColor}
                    dimension={dimensions.get(String(point.data.x))!.label}
                    series={groups.get(String(point.seriesId))!.label}
                    value={Number(point.data.y)}
                  />
                )}
              />
            )}
          </div>
        </div>
      )}
      {(radial || groupLabel) && (
        <ul className="mt-3 flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs text-custom-text-200">
          {legend.map(({ key, label, color }) => (
            <li key={key} className="flex items-center gap-1.5">
              <span className="h-2 w-2 shrink-0 rounded-sm" style={{ backgroundColor: color }} />
              <span className="break-all">{label}</span>
            </li>
          ))}
        </ul>
      )}
      {chart.overlapping && (
        <p className="mt-3 text-xs text-custom-text-200">
          An issue can appear in several categories. Each row total counts the issue only once.
        </p>
      )}
    </figure>
  );
};
