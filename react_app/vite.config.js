import {cpSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {defineConfig} from 'vite';

const repo = fileURLToPath(new URL('..', import.meta.url));

// 開發時由 Python 服務提供 API、地圖模組與靜態資源。
const proxy = Object.fromEntries(['/api', '/app/static', '/campus-map.mjs', '/campus-map-details.json', '/calendar', '/transport-map.json', '/campus-search.json']
  .map(path => [path, 'http://127.0.0.1:8000']));

// 建置時把地圖資源（MapLibre、地形圖磚、預覽圖）一起放進前端，
// 前端部署到靜態主機後，畫面與地圖底圖不必等後端喚醒。
let outDir;
const campusStatic = {
  name: 'campus-static',
  apply: 'build',
  configResolved(config) {
    outDir = resolve(config.root, config.build.outDir);
  },
  closeBundle() {
    cpSync(resolve(repo, 'static'), resolve(outDir, 'app/static'), {recursive: true});
  },
};

export default defineConfig({
  plugins: [campusStatic],
  server: {proxy, fs: {allow: [repo]}},
});
