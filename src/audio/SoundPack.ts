/**
 * Where a sound is. Normally each one is a file of its own. The itch.io build has too many files for that site,
 * so there every folder of short sounds is one `.pack`: a 4-byte length, a JSON list of [name, size], then the files.
 */
const PACKED = import.meta.env.MODE === 'itch';
const FOLDERS = ['./audio/announcer/titan/', './audio/announcer/siren/', './audio/announcer/', './audio/taunts/', './audio/sfx/'];
const packs = new Map<string, Promise<Map<string, string>>>();

async function open(folder: string): Promise<Map<string, string>> {
  const res = await fetch(`${folder.slice(0, -1)}.pack`);
  if (!res.ok) throw new Error(`No sounds at ${folder}`);
  const data = await res.arrayBuffer();
  const head = new DataView(data).getUint32(0, true);
  const list = JSON.parse(new TextDecoder().decode(new Uint8Array(data, 4, head))) as [string, number][];
  const urls = new Map<string, string>();
  let at = 4 + head;
  for (const [name, size] of list) {
    urls.set(name, URL.createObjectURL(new Blob([new Uint8Array(data, at, size)], { type: name.endsWith('.mp3') ? 'audio/mpeg' : name.endsWith('.wav') ? 'audio/wav' : 'audio/ogg' })));
    at += size;
  }
  return urls;
}

/** The address to play `path` from. Fetches its pack the first time. */
export function soundUrl(path: string): string | Promise<string> {
  const folder = PACKED ? FOLDERS.find((f) => path.startsWith(f)) : undefined;
  if (!folder) return path;
  let pack = packs.get(folder);
  if (!pack) {
    pack = open(folder);
    packs.set(folder, pack);
    // A dropped connection is not the end of it: the next sound asks again.
    pack.catch(() => packs.delete(folder));
  }
  return pack.then((urls) => urls.get(path.slice(folder.length)) ?? path, () => path);
}
