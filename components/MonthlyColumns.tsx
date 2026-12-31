import { bar, domain } from "@/lib/chart";
import { signed } from "@/lib/format";

export function MonthlyColumns({ values }: { values: number[] }) {
  const range = domain(values);
  const extreme = values.reduce((best, v, i) => (Math.abs(v) > Math.abs(values[best]) ? i : best), 0);
  return (
    <div className="columns">
      <ul>
        {values.map((value, index) => {
          const { start, size, zero } = bar(value, range);
          const tip = `${index + 1}. ay: ${signed(value, 1)} milyar TL`;
          const labeled = value !== 0 && (index === extreme || index === values.length - 1);
          return (
            <li key={index} data-tip={tip} tabIndex={0} aria-label={tip}>
              <span className="column-zero" style={{ bottom: `${zero}%` }} />
              <span
                className={value < 0 ? "column negative" : "column positive"}
                style={{ bottom: `${start}%`, height: `${size}%` }}
              >
                {labeled && <span className="column-value">{signed(value, 1)}</span>}
              </span>
            </li>
          );
        })}
      </ul>
      <div className="column-months" aria-hidden="true">
        {values.map((_, index) => (
          <span key={index}>{index + 1}</span>
        ))}
      </div>
      <p className="axis-title">Faiz değiştikten sonra kaçıncı ay</p>
    </div>
  );
}
