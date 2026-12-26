import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

// Load the same module as Vite, supplying its raw TSV imports without a browser.
const moduleUrl = new URL('../react_app/src/localization.js', import.meta.url);
const source = readFileSync(moduleUrl, 'utf8').replace(
  /^import (\w+) from '([^']+\.tsv)\?raw';$/gm,
  (_, binding, path) => `const ${binding} = ${JSON.stringify(readFileSync(new URL(path, moduleUrl), 'utf8'))};`,
);
const {createTranslator} = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));

test('own and other friend IDs remain distinct in every language', () => {
  for (const language of ['zh-TW', 'en', 'my', 'id']) {
    const t = createTranslator(language);
    assert.notEqual(t('我的好友 ID'), t('對方的好友 ID'));
    assert.equal(t.language, language);
  }
  assert.match(createTranslator('my')('我的好友 ID'), /ကိုယ်ပိုင်/);
});

test('switching languages changes labels, automatic activity and missing-key fallback', () => {
  const english = createTranslator('en');
  const indonesian = createTranslator('id');
  assert.equal(english('第二綜合大樓'), 'General Building II');
  assert.equal(indonesian('第二綜合大樓'), 'Gedung Serbaguna II');
  assert.equal(indonesian('正在上線性代數課'), 'Sedang kuliah: Aljabar Linear');
  assert.equal(createTranslator('zh-TW')('正在上線性代數課'), '正在上線性代數課');
  assert.equal(indonesian('測試用自由狀態'), '測試用自由狀態');
  assert.equal(createTranslator('unknown')('地圖'), '地圖');
});

const mapSource = readFileSync(new URL('../services/campus_map/campus_map.js', import.meta.url), 'utf8');
const context = vm.createContext({URL, window: {location: {href: 'https://example.test/'}},
  document: {createElement: () => ({setAttribute() {}})}});
vm.runInContext(mapSource.replace('export default function(', 'function renderCampusMap(')
  .replaceAll('import.meta.url', JSON.stringify('https://example.test/campus-map.mjs'))
  + '\nglobalThis.mapTest = {tr, updateLabels, refreshMapTranslations};', context);
const map = context.mapTest;

test('campus map uses its in-scope translation helper', () => {
  assert.doesNotMatch(mapSource, /\btranslate\s*\(/);
});

test('map labels refresh when only the language changes, keeping geometry intact', () => {
  let removed = 0;
  class Marker {
    setLngLat() {return this;}
    addTo() {return this;}
    remove() {removed++;}
  }
  const labels = [{name: '第二綜合大樓', display_name: '綜二館', priority: 1, lon: 121, lat: 25}];
  const state = {data: {messages: {}, density: '完整'}, mapData: {labels}, lib: {Marker}, labelMarkers: [],
    transportMarkers: new Map(), host: {querySelector() {}}, preview: {querySelector() {}},
    map: {getContainer: () => ({clientWidth: 800, clientHeight: 600}), project: () => ({x: 400, y: 300})}};
  map.updateLabels(state);
  assert.equal(state.labelMarkers[0].element.textContent, '綜二館');
  state.data.messages = createTranslator('id').messages;
  map.refreshMapTranslations(state);
  map.updateLabels(state);
  assert.equal(state.labelMarkers[0].element.textContent, 'Gedung Serbaguna II');
  assert.equal(state.mapData.labels, labels);
  assert.equal(removed, 1);
  assert.equal(map.tr(state, '正在上線性代數課'), 'Sedang kuliah: Aljabar Linear');
  state.data.messages = createTranslator('my').messages;
  map.refreshMapTranslations(state);
  map.updateLabels(state);
  assert.equal(state.labelMarkers[0].element.textContent, 'ဘက်စုံသုံး အဆောက်အအုံ ၂');
  assert.equal(removed, 2);
});
