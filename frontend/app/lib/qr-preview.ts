import QRCode from "qrcode";

interface QrPreviewOptions {
  content: string;
  fillColor: string;
  backColor: string;
  logoUrl?: string | null;
  size?: number;
}

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });
}

/** Client-side preview matching backend QR styling (H correction, centered logo). */
export async function generateQrPreview({
  content,
  fillColor,
  backColor,
  logoUrl,
  size = 280,
}: QrPreviewOptions): Promise<string> {
  const canvas = document.createElement("canvas");
  await QRCode.toCanvas(canvas, content, {
    width: size,
    margin: 2,
    color: { dark: fillColor, light: backColor },
    errorCorrectionLevel: "H",
  });

  if (logoUrl) {
    const ctx = canvas.getContext("2d");
    if (ctx) {
      const logo = await loadImage(logoUrl);
      const logoSize = Math.round(size * (80 / 290));
      const x = (size - logoSize) / 2;
      const y = (size - logoSize) / 2;
      const pad = 4;
      ctx.fillStyle = backColor;
      ctx.fillRect(x - pad, y - pad, logoSize + pad * 2, logoSize + pad * 2);
      ctx.drawImage(logo, x, y, logoSize, logoSize);
    }
  }

  return canvas.toDataURL("image/png");
}

export const COLOR_PRESETS = [
  { name: "Classic", fill: "#000000", back: "#ffffff" },
  { name: "Indigo", fill: "#4f46e5", back: "#ffffff" },
  { name: "Dark", fill: "#e2e8f0", back: "#0f172a" },
  { name: "Forest", fill: "#059669", back: "#ecfdf5" },
] as const;
