import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const req = JSON.parse(readFileSync(0, "utf8"));
const mod = await import(pathToFileURL(req.module).href);

const results = req.calls.map((c) => {
  try {
    // 定数（ANNIV_TYPES 等）を読むだけの呼び方
    if (c.get !== undefined) {
      if (!(c.get in mod)) {
        return { ok: false, error: `${c.get} is not exported from the module` };
      }
      return { ok: true, value: mod[c.get] };
    }
    const fn = mod[c.fn];
    if (typeof fn !== "function") {
      return { ok: false, error: `${c.fn} is not exported from the module` };
    }
    return { ok: true, value: fn(...c.args) };
  } catch (e) {
    return { ok: false, error: String((e && e.message) ?? e) };
  }
});

process.stdout.write(JSON.stringify(results));
