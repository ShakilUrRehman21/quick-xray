import { ImageResponse } from "next/og";

export const size = { width: 48, height: 48 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(
    <div style={{ width: 48, height: 48, background: "#234936", borderRadius: 10, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ width: 26, height: 26, border: "3px solid #fffefa", borderRadius: 5, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <div style={{ width: 34, height: 3, background: "#d6e6b8", display: "flex" }} />
      </div>
    </div>,
    size
  );
}
