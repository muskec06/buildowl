import qrcode from "qrcode-generator";
import { useMemo } from "react";

/** A QR code drawn as SVG (no image request; dark on white in both themes so phones read it). */
export function QrCode({ value, label }: { value: string; label: string }) {
  const { size, path } = useMemo(() => {
    const code = qrcode(0, "M");
    code.addData(value);
    code.make();
    const count = code.getModuleCount();
    const cells: string[] = [];
    for (let row = 0; row < count; row += 1)
      for (let col = 0; col < count; col += 1) if (code.isDark(row, col)) cells.push(`M${col + 4} ${row + 4}h1v1h-1z`);
    return { size: count + 8, path: cells.join("") }; // 4 modules of quiet zone on each side
  }, [value]);
  return (
    <svg role="img" aria-label={label} viewBox={`0 0 ${size} ${size}`} shapeRendering="crispEdges" className="size-48 rounded-md border border-border">
      <rect width={size} height={size} fill="#fff" />
      <path d={path} fill="#000" />
    </svg>
  );
}
