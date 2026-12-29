// A choice of one of a few levels as a row of buttons (radio buttons underneath): "none, mild, moderate, strong".
// Used by women's health and acute illness.
export function Segments({
  legend,
  name,
  options,
  value,
  onChange,
  wrap = false,
}: {
  legend: string;
  name: string;
  options: { value: number; label: string }[];
  value: number | null;
  onChange: (value: number) => void;
  wrap?: boolean;
}) {
  return (
    <fieldset className={wrap ? "segmented segmented--wrap" : "segmented"}>
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={option.value}>
          <input type="radio" name={name} checked={value === option.value} onChange={() => onChange(option.value)} />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}
