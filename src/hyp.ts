// Math.hypot(x, y) for the per-frame agent code: V8 runs Math.hypot as a variadic builtin that allocates on every
// call it doesn't inline (it was ~1.4 MB/s of the pedestrians' garbage). sqrt of the sum is inlined to one
// instruction and equal to hypot within an ulp at these magnitudes (no overflow risk for metres).
export const hyp = (x: number, y: number) => Math.sqrt(x * x + y * y);
