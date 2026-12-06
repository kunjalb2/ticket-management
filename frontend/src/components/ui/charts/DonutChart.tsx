export interface DonutChartDatum {
  label: string;
  value: number;
  color?: string;
}

export interface DonutChartProps {
  data: DonutChartDatum[];
  title?: string;
  size?: number;
  className?: string;
}

const DEFAULT_COLORS = [
  "#2563eb", // blue
  "#4f46e5", // indigo
  "#7c3aed", // violet
  "#d97706", // amber
  "#16a34a", // green
  "#dc2626", // red
  "#64748b", // slate
];

export function DonutChart({
  data,
  title,
  size = 160,
  className = "",
}: DonutChartProps) {
  const total = data.reduce((acc, d) => acc + (d.value > 0 ? d.value : 0), 0);

  if (data.length === 0 || total === 0) {
    return (
      <div className={`flex items-center justify-center p-4 text-xs italic text-gray-400 ${className}`}>
        No data to display
      </div>
    );
  }

  const ariaSummary = data.map((d) => `${d.label}: ${d.value}`).join(", ");
  const fullAriaLabel = title ? `${title}: ${ariaSummary}` : ariaSummary;

  const strokeWidth = 24;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const center = size / 2;

  let accumulatedPercent = 0;

  return (
    <div className={`flex flex-col sm:flex-row items-center gap-4 ${className}`}>
      <svg
        role="img"
        aria-label={fullAriaLabel}
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        className="shrink-0 -rotate-90 transform"
      >
        <circle
          cx={center}
          cy={center}
          r={radius}
          fill="none"
          stroke="#f3f4f6"
          strokeWidth={strokeWidth}
        />
        {data.map((datum, idx) => {
          if (datum.value <= 0) return null;
          const percent = datum.value / total;
          const strokeDasharray = `${percent * circumference} ${circumference}`;
          const strokeDashoffset = -accumulatedPercent * circumference;
          accumulatedPercent += percent;
          const color = datum.color ?? DEFAULT_COLORS[idx % DEFAULT_COLORS.length];

          return (
            <circle
              key={`${datum.label}-${idx}`}
              data-segment
              cx={center}
              cy={center}
              r={radius}
              fill="none"
              stroke={color}
              strokeWidth={strokeWidth}
              strokeDasharray={strokeDasharray}
              strokeDashoffset={strokeDashoffset}
            />
          );
        })}
      </svg>

      <ul className="grid grid-cols-2 sm:grid-cols-1 gap-1.5 text-xs">
        {data.map((datum, idx) => {
          const color = datum.color ?? DEFAULT_COLORS[idx % DEFAULT_COLORS.length];
          return (
            <li key={datum.label} className="flex items-center gap-2">
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: color }}
                aria-hidden="true"
              />
              <span className="text-gray-600">{datum.label}:</span>
              <span className="font-semibold text-gray-900">{datum.value}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default DonutChart;
