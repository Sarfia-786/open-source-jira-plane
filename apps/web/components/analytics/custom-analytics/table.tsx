import type { AnalyticsChart } from "helpers/analytics.helper";

export const AnalyticsTable: React.FC<{ chart: AnalyticsChart }> = ({ chart }) => {
  const { rows, series, dimensionLabel, measureLabel, groupLabel } = chart;
  return (
    <div className="mx-5 mb-5 overflow-x-auto rounded border border-custom-border-200">
      <table className="w-full whitespace-nowrap text-right text-xs tabular-nums">
        <caption className="sr-only">
          {measureLabel} by {dimensionLabel}
          {groupLabel && ` grouped by ${groupLabel}`}
        </caption>
        <thead className="bg-custom-background-90 text-custom-text-200">
          <tr>
            <th scope="col" className="px-4 py-3 text-left">
              {dimensionLabel}
            </th>
            <th scope="col" className="px-4 py-3">
              {measureLabel}
            </th>
            {groupLabel &&
              series.map((group) => (
                <th key={group.key} scope="col" className="px-4 py-3">
                  {group.label}
                </th>
              ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className="border-t border-custom-border-100 hover:bg-custom-background-90">
              <th scope="row" className="px-4 py-3 text-left font-medium">
                {row.label}
              </th>
              <td className="px-4 py-3 font-medium">{row.total.toLocaleString()}</td>
              {groupLabel &&
                series.map((group) => (
                  <td key={group.key} className="px-4 py-3">
                    {row.values[group.key].toLocaleString()}
                  </td>
                ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
