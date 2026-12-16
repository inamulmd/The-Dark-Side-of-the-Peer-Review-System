export function Brand() {
  return (
    <span className="brand">
      <svg
        viewBox="0 0 42 42"
        aria-hidden="true"
        width="41"
        height="41"
        fill="none"
        strokeWidth="3.1"
      >
        <circle cx="16" cy="17" r="12" stroke="currentColor" />
        <circle cx="26" cy="25" r="12" stroke="#9baaff" />
        <path d="M14 25a12 12 0 0 1 12-12" stroke="#9baaff" />
      </svg>
      PeerLens<span className="brand-ai">AI</span>
    </span>
  );
}

// A fixed, decorative contour drawing. No study or manuscript data is represented.
export function Contours() {
  const lines = Array.from({ length: 69 }, (_, i) => {
    const t = i / 68;
    const points = Array.from({ length: 105 }, (_, j) => {
      const x = j * 8 - 56;
      const crest = (c: number, w: number) => Math.exp(-(((x - c) / w) ** 2));
      const y =
        268 +
        152 * t -
        (198 - 28 * t) * crest(505 - 196 * t, 136 + 64 * t) -
        92 * crest(55 + 209 * t, 134 + 80 * t) +
        42 * Math.sin(x / 86 + 4 * t);
      return [x, Number(y.toFixed(1))];
    });
    return points;
  });
  return (
    <svg
      className="contours"
      preserveAspectRatio="none"
      aria-hidden="true"
      viewBox="0 0 700 490"
    >
      <defs>
        <linearGradient id="ink">
          <stop stopColor="#7791ff" />
          <stop offset=".48" stopColor="#97a5ff" />
          <stop offset="1" stopColor="#707aff" />
        </linearGradient>
        <pattern id="grid" width="25" height="25" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r="1" fill="#b8caff" opacity=".28" />
        </pattern>
      </defs>
      <rect width="700" height="490" fill="url(#grid)" />
      <g fill="none" stroke="url(#ink)" strokeWidth=".9">
        {lines.map((points, i) => (
          <polyline
            key={i}
            points={points.map((p) => p.join(",")).join(" ")}
            opacity={0.32 + (i % 8 === 0 ? 0.52 : 0.14)}
          />
        ))}
      </g>
      <g fill="#eef1ff">
        {[
          [62, 3],
          [25, 12],
          [79, 34],
          [41, 45],
          [57, 64],
        ].map(([j, i]) => {
          const [x, y] = lines[i][j];
          return (
            <g key={j}>
              <path
                d={`M${x} ${y - 68}v68`}
                stroke="#acbfff"
                strokeDasharray="3 5"
              />
              <circle cx={x} cy={y - 68} r="2" fill="#98aaff" />
              <circle cx={x} cy={y} r="12" opacity=".12" />
              <circle cx={x} cy={y} r="4" />
            </g>
          );
        })}
      </g>
    </svg>
  );
}
