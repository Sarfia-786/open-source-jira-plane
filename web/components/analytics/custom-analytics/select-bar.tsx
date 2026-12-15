import { AreaChart, BarChart3, Donut, LineChart, PieChart } from "lucide-react";
import { observer } from "mobx-react-lite";
import { Control, Controller, UseFormSetValue } from "react-hook-form";
// hooks
import { useProject } from "hooks/store";
// components
import { SelectProject, SelectSegment, SelectXAxis, SelectYAxis } from "components/analytics";
// types
import { IAnalyticsParams } from "@plane/types";

const chartTypes = [
  { value: "bar", label: "Bar", icon: BarChart3 },
  { value: "line", label: "Line", icon: LineChart },
  { value: "area", label: "Area", icon: AreaChart },
  { value: "pie", label: "Pie", icon: PieChart },
  { value: "donut", label: "Donut", icon: Donut },
] as const;

type Props = {
  control: Control<IAnalyticsParams, any>;
  setValue: UseFormSetValue<IAnalyticsParams>;
  params: IAnalyticsParams;
  fullScreen: boolean;
  isProjectLevel: boolean;
};

export const CustomAnalyticsSelectBar: React.FC<Props> = observer((props) => {
  const { control, setValue, params, fullScreen, isProjectLevel } = props;

  const { joinedProjectIds } = useProject();

  return (
    <div
      className={`grid items-center gap-4 px-5 py-2.5 ${
        isProjectLevel ? "grid-cols-1 sm:grid-cols-3" : "grid-cols-2"
      } ${fullScreen ? "md:py-5 lg:grid-cols-4" : ""}`}
    >
      {!isProjectLevel && (
        <div>
          <h6 className="text-xs text-custom-text-200">Project</h6>
          <Controller
            name="project"
            control={control}
            render={({ field: { value, onChange } }) => (
              <SelectProject value={value ?? undefined} onChange={onChange} projectIds={joinedProjectIds} />
            )}
          />
        </div>
      )}
      <div>
        <h6 className="text-xs text-custom-text-200">Measure (y-axis)</h6>
        <Controller
          name="y_axis"
          control={control}
          render={({ field: { value, onChange } }) => <SelectYAxis value={value} onChange={onChange} />}
        />
      </div>
      <div>
        <h6 className="text-xs text-custom-text-200">Dimension (x-axis)</h6>
        <Controller
          name="x_axis"
          control={control}
          render={({ field: { value, onChange } }) => (
            <SelectXAxis
              value={value}
              onChange={(val: string) => {
                if (params.segment === val) setValue("segment", null);

                onChange(val);
              }}
              params={params}
            />
          )}
        />
      </div>
      <div>
        <h6 className="text-xs text-custom-text-200">Group by</h6>
        <Controller
          name="segment"
          control={control}
          render={({ field: { value, onChange } }) => (
            <SelectSegment value={value} onChange={onChange} params={params} />
          )}
        />
      </div>
      <Controller
        name="chart_type"
        control={control}
        render={({ field: { value, onChange } }) => (
          <div className="col-span-full flex flex-wrap gap-1" role="group" aria-label="Chart type">
            {chartTypes.map(({ value: type, label, icon: Icon }) => (
              <button
                key={type}
                type="button"
                aria-pressed={type === value}
                onClick={() => onChange(type)}
                className={`flex items-center gap-1.5 rounded px-2.5 py-1.5 text-xs ${
                  type === value
                    ? "bg-custom-primary-100 text-white"
                    : "text-custom-text-200 hover:bg-custom-background-80"
                }`}
              >
                <Icon aria-hidden="true" className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>
        )}
      />
    </div>
  );
});
