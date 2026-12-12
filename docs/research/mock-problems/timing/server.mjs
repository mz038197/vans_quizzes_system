// VC-161 static server: page, bench-core, mock problems, unkernel, Pyodide, image. POST /save writes results.
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import zlib from "node:zlib";
const map = { "/mock/": path.resolve(process.env.MOCK_DIR || "..") + "/", "/img/": path.resolve(process.env.IMG_DIR || "img") + "/",
  "/uk/": path.resolve("node_modules/unkernel/dist") + "/", "/py/": path.resolve("node_modules/pyodide") + "/" };
const types = { ".html": "text/html; charset=utf-8", ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".json": "application/json", ".zip": "application/zip" };
const gz = new Map();
http.createServer((req, res) => {
  const u = new URL(req.url, "http://x");
  if (req.method === "POST" && u.pathname === "/save") { let b = ""; req.on("data", (d) => (b += d)); req.on("end", () => { fs.writeFileSync(path.resolve(`results-browser-${u.searchParams.get("name")}.json`), b); res.end("ok"); }); return; }
  let file = path.resolve("." + (u.pathname === "/" ? "/page.html" : u.pathname));
  for (const [p, d] of Object.entries(map)) if (u.pathname.startsWith(p)) file = d + decodeURIComponent(u.pathname.slice(p.length));
  if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.statusCode = 404; res.end(); return; }
  const h = { "Content-Type": types[path.extname(file)] || "application/octet-stream", "Cache-Control": "no-store", "Accept-Ranges": "bytes" };
  const size = fs.statSync(file).size;
  const range = req.headers.range && /bytes=(\d+)-(\d*)/.exec(req.headers.range);
  if (range) { const a = +range[1], b = range[2] ? Math.min(+range[2], size - 1) : size - 1;
    res.writeHead(206, { ...h, "Content-Range": `bytes ${a}-${b}/${size}`, "Content-Length": b - a + 1 }); fs.createReadStream(file, { start: a, end: b }).pipe(res); return; }
  if (file.endsWith(".wasm") && /gzip/.test(req.headers["accept-encoding"] || "")) {
    if (!gz.has(file)) gz.set(file, zlib.gzipSync(fs.readFileSync(file), { level: 9 }));
    const body = gz.get(file); res.writeHead(200, { ...h, "Content-Encoding": "gzip", "Content-Length": body.length }); res.end(body); return; }
  res.writeHead(200, { ...h, "Content-Length": size }); fs.createReadStream(file).pipe(res);
}).listen(8161, "127.0.0.1", () => console.log("http://localhost:8161/"));
