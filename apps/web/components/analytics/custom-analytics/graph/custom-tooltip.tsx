type Props = {
  dimension: string;
  series: string;
  color: string;
  value: number;
};

export const CustomTooltip: React.FC<Props> = ({ dimension, series, color, value }) => (
  <div className="rounded border border-custom-border-200 bg-custom-background-100 px-3 py-2 text-xs shadow-sm">
    <div className="font-medium">{dimension}</div>
    <div className="mt-1 flex items-center gap-2">
      <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: color }} />
      <span>{series}</span>
      <strong>{value.toLocaleString()}</strong>
    </div>
  </div>
);
