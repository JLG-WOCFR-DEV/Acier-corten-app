import { panelFormatGroups, type PanelDimensions } from '../panelFormats';

const formatKey = ([width, height]: PanelDimensions) => `${width}x${height}`;
const formats = panelFormatGroups.flatMap((group) => group.formats);
const dimensionsByKey = new Map(formats.map(({ size }) => [formatKey(size), size]));

export default function PanelFormatSelect({
  widthMm,
  heightMm,
  onChange,
  className = 'field',
}: {
  widthMm: number;
  heightMm?: number;
  onChange: (size: PanelDimensions) => void;
  className?: string;
}) {
  const key = heightMm === undefined ? '' : formatKey([widthMm, heightMm]);
  return (
    <label className={className}>
      <span>Format préréglé</span>
      <select
        value={dimensionsByKey.has(key) ? key : ''}
        onChange={(event) => {
          const size = dimensionsByKey.get(event.target.value);
          if (size) onChange(size);
        }}
      >
        <option value="" disabled>
          Dimensions personnalisées
        </option>
        {panelFormatGroups.map(({ market, formats }) => (
          <optgroup key={market} label={market}>
            {formats.map(({ size, label }) => (
              <option key={formatKey(size)} value={formatKey(size)}>
                {label}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
