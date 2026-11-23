import {defineConfig} from 'vite';

const proxy = Object.fromEntries([
  '/api', '/app/static', '/campus-map.mjs', '/campus-map.css',
  '/departments.json', '/interface-messages.tsv',
].map(path => [path, 'http://127.0.0.1:8000']));

export default defineConfig({server: {proxy}});
