import fs from "node:fs";
import { createKernel } from "unkernel";
const M = (process.env.MOCK_DIR || "..") + "/";
const vm = await createKernel({ distro: process.env.UNKERNEL_IMG || "img/alpine-tccpy.erofs", memoryMiB: 512 });
const t = async (label, fn) => { const ts=[]; let r; for (let i=0;i<3;i++){const a=performance.now(); r=await fn(); ts.push(performance.now()-a);} ts.sort((x,y)=>x-y); console.log(label, Math.round(ts[1]), "ms", "out", (r.stdout||"").length, r.exitCode); };
for (const p of ["N","S"]) {
  const inp = fs.readFileSync(M+p+"/tests/large-1.in","utf8");
  await vm.exec("sh",["-c",`cat > /tmp/${p}.c`],{input:fs.readFileSync(M+p+"/sol.c","utf8")});
  await vm.exec("sh",["-c",`cat > /tmp/${p}.py`],{input:fs.readFileSync(M+p+"/sol.py","utf8")});
  await vm.exec("tcc",["-o",`/tmp/${p}`,`/tmp/${p}.c`]);
  await vm.exec("sh",["-c",`cat > /tmp/${p}.in`],{input:inp});
  await t(`${p} cat (stdin->stdout pipe only)`, () => vm.exec("cat",[],{input:inp}));
  await t(`${p} wc -c (stdin only)`, () => vm.exec("wc",["-c"],{input:inp}));
  await t(`${p} tcc bin, stdin from exec`, () => vm.exec(`/tmp/${p}`,[],{input:inp}));
  await t(`${p} tcc bin, file in VM, out to /dev/null`, () => vm.exec("sh",["-c",`/tmp/${p} < /tmp/${p}.in > /dev/null`]));
  await t(`${p} python3 sol.py, file in VM, /dev/null`, () => vm.exec("sh",["-c",`python3 /tmp/${p}.py < /tmp/${p}.in > /dev/null`]));
  await t(`${p} python3 -c pass`, () => vm.exec("python3",["-c","pass"]));
}
await vm.stop(); process.exit(0);
