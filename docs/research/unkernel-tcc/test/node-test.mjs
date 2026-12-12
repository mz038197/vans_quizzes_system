import { createKernel } from "unkernel";
const img = process.argv[2];
const t0 = performance.now();
const vm = await createKernel({ distro: img, memoryMiB: 512 });
const t1 = performance.now();
const r0 = await vm.exec("true");
const t2 = performance.now();
const src = '#include <stdio.h>\nint main(){int a,b;scanf("%d %d",&a,&b);printf("%d\\n",a+b);return 0;}\n';
let r;
if (img.includes("py") && !img.includes("tcc")) {
  r = await vm.exec("python3", ["-c", "a,b=map(int,input().split());print(a+b)"], { input: "2 5\n" });
} else {
  await vm.exec("sh", ["-c", "cat > /tmp/a.c"], { input: src });
  r = await vm.exec("tcc", ["-run", "/tmp/a.c"], { input: "2 5\n" });
}
const t3 = performance.now();
let r2 = null, t4 = t3;
if (img.includes("tccpy")) { r2 = await vm.exec("python3", ["-c", "print(sum(range(10)))"]); t4 = performance.now(); }
console.log(JSON.stringify({ img, createKernel: Math.round(t1 - t0), firstExec: Math.round(t2 - t0), run: Math.round(t3 - t2), r, r2, py: Math.round(t4 - t3) }));
await vm.stop();
process.exit(0);
