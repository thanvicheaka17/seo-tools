/** Reads what the user dropped: a file as-is, or a folder packed into a ZIP. */

const CRC_TABLE = Uint32Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(data: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of data) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

/** Uncompressed ZIP; enough to send a folder as one upload. */
async function zipFiles(files: { path: string; file: File }[], name: string): Promise<File> {
  if (files.length > 0xffff) throw new Error("This folder has too many files. ZIP it first.");
  const body: BlobPart[] = [];
  const directory: BlobPart[] = [];
  let offset = 0;
  let directorySize = 0;

  for (const { path, file } of files) {
    const nameBytes = new TextEncoder().encode(path);
    const data = new Uint8Array(await file.arrayBuffer());

    // Fields shared by the local header and the central directory entry.
    const common = new DataView(new ArrayBuffer(26));
    common.setUint16(0, 20, true); // version needed
    common.setUint16(2, 0x0800, true); // UTF-8 names
    common.setUint16(8, 0x21, true); // date: 1980-01-01
    common.setUint32(10, crc32(data), true);
    common.setUint32(14, data.length, true);
    common.setUint32(18, data.length, true);
    common.setUint16(22, nameBytes.length, true);

    const local = new DataView(new ArrayBuffer(4));
    local.setUint32(0, 0x04034b50, true);
    body.push(local.buffer, common.buffer, nameBytes, data);

    const entry = new DataView(new ArrayBuffer(6));
    entry.setUint32(0, 0x02014b50, true);
    entry.setUint16(4, 20, true); // version made by
    const tail = new DataView(new ArrayBuffer(14));
    tail.setUint32(10, offset, true);
    directory.push(entry.buffer, common.buffer, tail.buffer, nameBytes);

    offset += 30 + nameBytes.length + data.length;
    directorySize += 46 + nameBytes.length;
  }

  const end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true);
  end.setUint16(8, files.length, true);
  end.setUint16(10, files.length, true);
  end.setUint32(12, directorySize, true);
  end.setUint32(16, offset, true);
  return new File([...body, ...directory, end.buffer], name, { type: "application/zip" });
}

async function listFolder(folder: FileSystemDirectoryEntry): Promise<{ path: string; file: File }[]> {
  const found: { path: string; file: File }[] = [];
  const reader = folder.createReader();
  // readEntries returns the folder in batches; an empty batch means the end.
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) =>
      reader.readEntries(resolve, reject),
    );
    if (!batch.length) return found;
    for (const entry of batch) {
      if (entry.isDirectory) {
        found.push(...(await listFolder(entry as FileSystemDirectoryEntry)));
      } else {
        const file = await new Promise<File>((resolve, reject) =>
          (entry as FileSystemFileEntry).file(resolve, reject),
        );
        found.push({ path: entry.fullPath.replace(/^\//, ""), file });
      }
    }
  }
}

/** Returns null when the drop holds no file (e.g. dragged from an editor). */
export async function readDroppedFile(data: DataTransfer): Promise<File | null> {
  // Both must be read before the first await: the browser clears them after the event.
  const file = data.files[0] ?? null;
  const item = Array.from(data.items).find((i) => i.kind === "file");
  const entry = item?.webkitGetAsEntry?.();

  if (!entry?.isDirectory) return file;
  const files = await listFolder(entry as FileSystemDirectoryEntry);
  if (!files.length) throw new Error("This folder is empty");
  return zipFiles(files, `${entry.name}.zip`);
}
