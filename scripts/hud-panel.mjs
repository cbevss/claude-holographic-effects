// Draws a HUD panel from a JSON spec (templates/hud-panel.json) on a 2D canvas, in white on
// transparent; createPanelMaterial tints it. Sizes are fractions of the panel height so the same
// spec works at any texture resolution.

/** Cap height on screen for a type size given as a fraction of panel height. */
export function capHeightPx(sizeFraction, panelScreenHeightPx, capRatio = 0.7) {
  return sizeFraction * panelScreenHeightPx * capRatio;
}

export function validatePanel(spec, panelScreenHeightPx, minCapPx = 14) {
  const problems = [];
  if (!spec.title || !Array.isArray(spec.rows) || spec.rows.length === 0) {
    return ['a panel needs a title and at least one row'];
  }
  if (spec.rows.length > 6) problems.push(`${spec.rows.length} rows: a viewer reads about six in a product shot`);
  const smallest = capHeightPx(spec.labelSize, panelScreenHeightPx);
  if (smallest < minCapPx) {
    problems.push(`label cap height is ${smallest.toFixed(1)} px on screen; raise labelSize or the panel (minimum ${minCapPx})`);
  }
  for (const row of spec.rows) {
    if (typeof row.value !== 'number' || row.value < 0 || row.value > 1) problems.push(`row ${row.label}: value must be 0 to 1`);
  }
  return problems;
}

/** progress (0 to 1) animates bars and numbers. */
export function drawPanel(ctx, width, height, spec, progress = 1) {
  const u = height;
  const pad = 0.07 * u;
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = 'rgba(255,255,255,0.06)';
  ctx.fillRect(0, 0, width, height);

  ctx.strokeStyle = 'rgba(255,255,255,0.9)';
  ctx.lineWidth = Math.max(2, 0.006 * u);
  const corner = 0.09 * u, edge = ctx.lineWidth;
  for (const [x, y, dx, dy] of [[edge, edge, 1, 1], [width - edge, edge, -1, 1],
    [edge, height - edge, 1, -1], [width - edge, height - edge, -1, -1]]) {
    ctx.beginPath();
    ctx.moveTo(x + dx * corner, y);
    ctx.lineTo(x, y);
    ctx.lineTo(x, y + dy * corner);
    ctx.stroke();
  }

  ctx.fillStyle = '#fff';
  ctx.textBaseline = 'alphabetic';
  ctx.font = `600 ${spec.titleSize * u}px sans-serif`;
  ctx.fillText(spec.title, pad, pad + spec.titleSize * u * 0.8);
  let y = pad + spec.titleSize * u * 1.25;
  ctx.fillRect(pad, y, (width - 2 * pad) * Math.min(1, progress * 2), Math.max(1, 0.004 * u));

  const step = (height - y - pad) / spec.rows.length;
  ctx.font = `500 ${spec.labelSize * u}px sans-serif`;
  spec.rows.forEach((row, i) => {
    const p = Math.min(1, Math.max(0, progress * 1.6 - i * 0.12));
    const base = y + step * i + step * 0.55;
    ctx.globalAlpha = p;
    ctx.fillText(row.label, pad, base);
    ctx.textAlign = 'right';
    ctx.fillText(`${Math.round(row.value * row.scale * p)}${row.unit}`, width - pad, base);
    ctx.textAlign = 'left';
    const barY = base + step * 0.18;
    ctx.globalAlpha = p * 0.3;
    ctx.fillRect(pad, barY, width - 2 * pad, 0.018 * u);
    ctx.globalAlpha = p;
    ctx.fillRect(pad, barY, (width - 2 * pad) * row.value * p, 0.018 * u);
  });
  ctx.globalAlpha = 1;
}
