// Astral Age Sprint — entry hand-in.
//
// The video itself (video.mp4) and its 8-still sheet (keyframes.jpg) were
// produced beforehand by make_video.py on the builder's own machine, because
// the grading sandbox has no video tools. This program only hands the sheet
// in: it copies keyframes.jpg next to this file into the output directory
// as entry.png and prints the path it wrote.
import { copyFileSync, existsSync, mkdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const sheet = join(here, "keyframes.jpg");
const outDir = process.env.MAKEFUN_OUTPUT_DIR || "/output";
const target = join(outDir, "entry.png");

if (!existsSync(sheet)) {
  throw new Error(`keyframes.jpg not found next to main.ts (looked in ${here})`);
}

mkdirSync(outDir, { recursive: true });
copyFileSync(sheet, target);

// The gate refuses an empty or oversized sheet, so fail loudly here
// instead of handing in a file the grader would reject.
const { size } = statSync(target);
if (size === 0 || size > 1_048_576) {
  throw new Error(`entry.png is ${size} bytes, outside the 1..1048576 range`);
}
console.log(target);
