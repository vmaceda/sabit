/** Tries a download up to three times: a server that is busy for a moment should not cost anybody a stage. */
export async function retry<T>(get: () => Promise<T>, pause = 400): Promise<T> {
  for (let left = 2; ; left--) {
    try {
      return await get();
    } catch (e) {
      if (left === 0) throw e;
      await new Promise((r) => { setTimeout(r, pause); });
      pause *= 3;
    }
  }
}
