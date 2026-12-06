export interface BarChartDatum {
  label: string;
  value: number;
  color?: string;
}

export interface BarChartProps {
  data: BarChartDatum[];
  title?: string;
  height?: number;
  className?: string;
}

const DEFAULT_BAR_COLOR = "#3b82f6";

export function BarChart({
  data,
  title,
  height = 140,
  className = "",
}: BarChartProps) {
  const total = data.reduce((acc, d) => acc + (d.value > 0 ? d.value : 0), 0);

  if (data.length === 0 || total === 0) {
    return (
      <div className={`flex items-center justify-center p-4 text-xs italic text-gray-400 ${className}`}>
        No data to display
      </div>
    );
  }

  const maxValue = Math.max(...data.map((d) => d.value), 1);
  const ariaSummary = data.map((d) => `${d.label}: ${d.value}`).join(", ");
  const fullAriaLabel = title ? `${title}: ${ariaSummary}` : ariaSummary;

  const barWidth = 28;
  const gap = 16;
  const paddingX = 20;
  const chartWidth = paddingX * 2 + data.length * barWidth + (data.length - 1) * gap;
  const chartHeight = height - 30; // leave room for labels at bottom

  return (
    <div className={`w-full overflow-x-auto ${className}`}>
      <svg
        role="img"
        aria-label={fullAriaLabel}
        width={chartWidth}
        height={height}
        viewBox={`0 0 ${chartWidth} ${height}`}
        className="mx-auto block"
      >
        {data.map((datum, idx) => {
          const barHeight = Math.max((datum.value / maxValue) * (chartHeight - 10), datum.value > 0 ? 4 : 0);
          const x = paddingX + idx * (barWidth + gap);
          const y = chartHeight - barHeight;
          const color = datum.color ?? DEFAULT_BAR_COLOR;

          return (
            <g key={datum.label}>
              <rect
                data-bar
                x={x}
                y={y}
                width={barWidth}
                height={barHeight}
                rx={3}
                fill={color}
              />
              <text
                x={x + barWidth / 2}
                y={y - 4}
                textAnchor="middle"
                fontSize="10"
                fontWeight="bold"
                fill="#374151"
              >
                {datum.value}
              </text>
              <text
                x={x + barWidth / 2}
                y={height - 8}
                textAnchor="middle"
                fontSize="10"
                fill="#6b7280"
              >
                {datum.label.length > 8 ? `${datum.label.slice(0, 7)}…` : datum.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default BarChart;
