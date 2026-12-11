const STYLES = {
  "街道細節": "https://tiles.openfreemap.org/styles/liberty",
  "夜間": "https://tiles.openfreemap.org/styles/dark",
};

function tr(state, source, ...args) {
  const messages = state.data.messages || {};
  const course = /^正在上(.+)課$/.exec(source || "");
  const text = messages[source] || (course && messages["正在上{0}課"]
    ? messages["正在上{0}課"].replace("{0}", messages[course[1]] || course[1]) : source) || "";
  return args.length ? text.replace(/\{(\d+)\}/g, (_, index) => args[index] ?? "") : text;
}
const LANDMARKS = [
  {name: "十八尖山", lon: 120.9846069, lat: 24.7925323, kind: "park",
    description: "清大校本部西側的森林公園，地圖保留公園內的山坡起伏。",
    source: "https://www.taiwan.net.tw/m1.aspx?id=10867&sno=0001109"},
  {name: "田徑場", lon: 120.99007, lat: 24.79419, kind: "sport",
    description: "新體育館、桌球館及游泳池前方的操場，跑道內側是足球場。",
    source: "https://my.nthu.edu.tw/~physical/placeView.html"},
  {name: "成功湖", lon: 120.995526, lat: 24.79355, kind: "lake",
    description: "清華代表性的湖畔景觀，設有環湖步道與進步碼頭。",
    source: "https://www.nthu.edu.tw/hotNews/content/1143",
    photo: "https://thumb.wikimedia.org/wikipedia/commons/thumb/8/87/Cheng_Kung_Lake_%E6%88%90%E5%8A%9F%E6%B9%96_2026-11-18.jpg/330px-Cheng_Kung_Lake_%E6%88%90%E5%8A%9F%E6%B9%96_2026-11-18.jpg",
    photoPage: "https://commons.wikimedia.org/wiki/File:Cheng_Kung_Lake_%E6%88%90%E5%8A%9F%E6%B9%96_2026-11-18.jpg",
    author: "T Gordon Cheng"},
  {name: "寄梅亭", lon: 120.9951102, lat: 24.7935722, kind: "building",
    description: "沿克恭橋走上湖心島，就能抵達寄梅亭。亭名紀念清華校長周貽春。",
    source: "https://attractions.site.nthu.edu.tw/p/406-1515-186930,r11.php"},
  {name: "總圖書館", kind: "building", description: "旺宏館由四層弧形前棟、七層書本造型後棟及玻璃中庭組成。",
    source: "https://attractions.site.nthu.edu.tw/p/406-1515-187049,r8697.php",
    photo: "https://thumb.wikimedia.org/wikipedia/commons/thumb/f/f3/NTHU_Main_Library_20240406_03.jpg/960px-NTHU_Main_Library_20240406_03.jpg",
    photoPage: "https://commons.wikimedia.org/wiki/File:NTHU_Main_Library_20240406_03.jpg",
    author: "Yu tptw"},
  {name: "台達館", kind: "building", description: "校本部重要教學研究建築。",
    source: "https://www.nthu.edu.tw/campusmap",
    photo: "https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e7/%E5%9C%8B%E7%AB%8B%E6%B8%85%E8%8F%AF%E5%A4%A7%E5%AD%B8%E5%8F%B0%E9%81%94%E9%A4%A8.jpg/330px-%E5%9C%8B%E7%AB%8B%E6%B8%85%E8%8F%AF%E5%A4%A7%E5%AD%B8%E5%8F%B0%E9%81%94%E9%A4%A8.jpg",
    photoPage: "https://commons.wikimedia.org/wiki/File:%E5%9C%8B%E7%AB%8B%E6%B8%85%E8%8F%AF%E5%A4%A7%E5%AD%B8%E5%8F%B0%E9%81%94%E9%A4%A8.jpg",
    author: "吱吱瓜"},
  {name: "名人堂", kind: "building", description: "清華校友與校園歷史展示空間。",
    source: "https://alumni.site.nthu.edu.tw/p/412-1346-11829.php?Lang=zh-tw"},
];
const MAP_BACKGROUND = "#eef0e6";
// 柔和的暖色光源，讓建築背光面不會太暗，整體像日系插畫地圖。
const SOFT_LIGHT = {anchor: "viewport", color: "#fff8ec", intensity: 0.28, position: [1.4, 205, 38]};
const LOCAL_STYLE = {version: 8, sources: {}, light: SOFT_LIGHT,
  layers: [{id: "background", type: "background", paint: {"background-color": MAP_BACKGROUND}}]};
const CAMPUS_TERRAIN_EXAGGERATION = 1.2;

function styleFor(choice) {
  return STYLES[choice] || LOCAL_STYLE;
}

const CONSTRUCTION_SLOGAN = "打造未來的清華";

function constructionSign(state) {
  const sign = document.createElement("div");
  sign.className = "construction-sign";
  const slogan = document.createElement("strong");
  slogan.textContent = tr(state, CONSTRUCTION_SLOGAN);
  sign.append(slogan);
  return sign;
}

function addConstructionSite(state) {
  const {map, mapData} = state;
  if (!mapData.construction) return;
  map.addSource("campus-construction", {type: "geojson", data: mapData.construction});
  map.addLayer(mapData.layers.construction);
  if (!state.constructionMarker) {
    state.constructionMarker = new state.lib.Marker({element: constructionSign(state), anchor: "bottom"})
      .setLngLat(mapData.construction_position).addTo(map);
  }
}

// 已探索：自己打卡過的建築換成淡綠色（有好友在裡面時仍以好友的顏色為主）
const VISITED_COLOR = "#cfe0bf";

function updateBuildingOccupancy(state) {
  const signature = JSON.stringify([state.data.people, state.data.visited || []]);
  if (signature === state.occupancySignature && state.buildingData) return;
  const visited = new Set(state.data.visited || []);
  const features = state.mapData.buildings.features.map(feature => ({...feature, properties: {...feature.properties}}));
  for (const {properties} of features) {
    if (properties.campus && visited.has(properties.name)) {
      properties.color = VISITED_COLOR;
      properties.visited = true;
    }
  }
  const occupants = new Map();
  for (const person of state.data.people) {
    if (!features[person.building]) continue;
    if (!occupants.has(person.building)) occupants.set(person.building, []);
    occupants.get(person.building).push(person);
  }
  for (const [index, people] of occupants) {
    const props = features[index].properties;
    // 點建築時列出在裡面的好友與他們可能在做的事
    props.occupants = JSON.stringify(people.map(person => [person.name, personActivity(state, person)]));
    if (props.campus) props.color = "#efd3b4";
  }
  state.buildingData = {type: "FeatureCollection", features};
  state.occupancySignature = signature;
  state.map?.getSource("campus-buildings")?.setData(state.buildingData);
}

function addScenery(state) {
  const {map, mapData} = state;
  if (map.getSource("campus-ground")) return;
  for (const [id, data] of Object.entries({
    "campus-boundary": mapData.boundary,
    "campus-ground": mapData.ground,
    "campus-roads": mapData.roads,
    "campus-sports-ground": mapData.sports,
  })) {
    const source = {type: "geojson", data};
    if (id === "campus-ground") {
      source.attribution = '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>';
    }
    map.addSource(id, source);
  }
  for (const layer of mapData.layers.scenery) map.addLayer(layer);
}

function addSurroundings(state) {
  const {map, surroundings} = state;
  if (!surroundings || !map?.getLayer("campus-floor") || map.getSource("campus-surroundings") ||
      (STYLES[state.styleChoice] && !state.onlineStyleFailed)) return;
  map.addSource("campus-surroundings", {type: "geojson", data: surroundings});
  for (const layer of state.mapData.layers.surroundings) map.addLayer(layer, "campus-floor");
}

function addBuildings(state) {
  if (state.map.getSource("campus-buildings")) return;
  state.map.addSource("campus-buildings", {type: "geojson", data: state.buildingData});
  for (const layer of state.mapData.layers.buildings) state.map.addLayer(layer);
}

function addDetails(state) {
  const {map, details} = state;
  if (!details || !map?.getLayer("campus-buildings-3d") || map.getSource("campus-architecture")) return;
  state.architecture = {...details.architecture};
  map.addSource("campus-architecture", {type: "geojson",
    data: {type: "FeatureCollection", features: [state.architecture.bridge]}});
  map.addLayer({id: "campus-foundations", type: "fill-extrusion", source: "campus-architecture",
    filter: ["==", ["get", "foundation"], true],
    paint: {"fill-extrusion-color": "#d4cdbd", "fill-extrusion-base": 0,
      "fill-extrusion-height": ["get", "top"]}}, "campus-buildings-3d");
  const before = map.getLayer("campus-construction") ? "campus-construction" : undefined;
  map.addLayer({id: "campus-windows", type: "fill-extrusion", source: "campus-architecture", minzoom: 15,
    filter: ["!", ["has", "foundation"]],
    paint: {"fill-extrusion-color": ["get", "color"], "fill-extrusion-base": ["get", "base"],
      "fill-extrusion-height": ["get", "top"], "fill-extrusion-opacity": 0.92}}, before);
  map.addSource("campus-trees", {type: "geojson", data: details.trees});
  for (const layer of state.mapData.layers.trees) map.addLayer(layer, before);
  alignArchitecture(state);
}

function alignArchitecture(state) {
  const source = state.map.getSource("campus-architecture");
  const architecture = state.architecture;
  if (!source || !architecture) return;

  // Each small window polygon gets its own terrain offset in MapLibre.
  // Compensate for the difference so its floors line up with the parent wall.
  const elevation = (point) => state.map.queryTerrainElevation(point) ?? 0;
  const wallElevations = architecture.wallAnchors.map(elevation);
  const offsetAt = (wall, point) => Math.round((wallElevations[wall] - elevation(point)) * 10) / 10;
  const offsets = architecture.columns.map(({wall, windowAnchor}) => offsetAt(wall, windowAnchor));
  // MapLibre's walls extend 10 m below their anchor. Extend their footings on steeper sides.
  const footings = architecture.foundations.map(({wall, anchor}) => Math.max(0, offsetAt(wall, anchor) - 7));
  if (architecture.offsets && offsets.every((offset, index) => offset === architecture.offsets[index]) &&
      footings.every((height, index) => height === architecture.footings[index])) return;
  architecture.offsets = offsets;
  architecture.footings = footings;

  const features = [architecture.bridge];
  architecture.foundations.forEach(({geometry}, index) => {
    if (footings[index] > 0) features.push({type: "Feature", geometry,
      properties: {foundation: true, top: footings[index]}});
  });
  architecture.columns.forEach(({geometry, rows, color}, index) => {
    const offset = offsets[index];
    for (const row of rows) {
      const top = row.top + offset;
      // A positive base prevents the extrusion shader from extending the window into the ground.
      const base = Math.max(0.05, row.base + offset);
      if (top - base < 0.1) continue;
      features.push({type: "Feature", geometry, properties: {base, top, color}});
    }
  });
  source.setData({type: "FeatureCollection", features});
}

function addCampusTerrain(state) {
  const {map} = state;
  if (map.getSource("campus-elevation")) return;
  map.addSource("campus-elevation", {
    type: "raster-dem", encoding: "terrarium", tileSize: 256, minzoom: 14, maxzoom: 14,
    bounds: [120.959473, 24.766785, 121.02539, 24.806681],
    tiles: [`${LOCAL_ASSETS.href}terrain/{z}/{x}/{y}.png`],
    attribution: `${translate(state, "高程資料")}: <a href="https://registry.opendata.aws/terrain-tiles/">Mapzen Terrain Tiles</a>`,
  });
  map.setTerrain({source: "campus-elevation", exaggeration: CAMPUS_TERRAIN_EXAGGERATION});
  // Shade the ground above the land colors, below water, paths and buildings.
  map.addLayer({
    id: "campus-relief", type: "hillshade", source: "campus-elevation",
    paint: {
      "hillshade-illumination-anchor": "map",
      "hillshade-illumination-direction": 315,
      "hillshade-exaggeration": 0.3,
      "hillshade-shadow-color": "#8f9384",
      "hillshade-accent-color": "#a3a593",
      "hillshade-highlight-color": "#fffaf0",
    },
  }, "campus-water");
}

function transportItems(state) {
  return [
    ...(state.data.bikes || []).map(bike => ({...bike, id: bike.station_no, type: "bike"})),
    ...state.movingBuses,
    ...(state.data.bus_stops || []).map(stop => ({...stop, type: "stop"})),
  ];
}

function positionScheduledBus(trip, nowMs) {
  const elapsed = (nowMs - trip.departure_ms) / 1000;
  if (elapsed < 0) return null;
  const routePosition = elapsed + trip.start_seconds;
  const leg = BUS_ROUTES[trip.line]?.find(item => item.start <= routePosition && routePosition < item.end);
  if (!leg?.distance) return null;
  const along = (routePosition - leg.start) / (leg.end - leg.start) * leg.distance;
  const segment = leg.segments.find(item => along < item.start + item.length) || leg.segments.at(-1);
  const t = Math.min(1, (along - segment.start) / segment.length);
  return {...trip, type: "bus", heading: segment.heading, next_stop: leg.next_stop,
    lng: segment.a[0] + (segment.b[0] - segment.a[0]) * t,
    lat: segment.a[1] + (segment.b[1] - segment.a[1]) * t};
}

function refreshBusAnimation(state) {
  const time = performance.now();
  const serverMs = state.data.server_time_ms;
  // Use a monotonic clock between server updates so delayed refreshes do not move buses backward.
  if (!state.busClock || (serverMs && Math.abs(serverMs - (state.busClock.server + time - state.busClock.client)) > 5000)) {
    state.busClock = {server: serverMs || Date.now(), client: time};
  }
  if (!state.data.bus_trips?.length) {
    clearInterval(state.busTimer);
    state.busTimer = null;
    state.movingBuses = [];
    return;
  }
  if (state.busTimer) return;
  const tick = () => {
    const now = performance.now();
    const scheduleTime = state.busClock.server + now - state.busClock.client;
    const buses = state.data.bus_trips.map(trip => positionScheduledBus(trip, scheduleTime)).filter(Boolean);
    if (!buses.length && !state.movingBuses.length) return;
    state.movingBuses = buses;
    if (state.preview.hidden) {
      if (state.map?.getSource("campus-moving-buses")) updateTransport(state);
    } else if (now - (state.lastBusPreview || 0) >= 200) {
      state.lastBusPreview = now;
      drawCampusPreview(state);
    }
  };
  tick();
  state.busTimer = setInterval(tick, 80);
}

function transportBox(item, [x, y, width, length, base, top, color]) {
  const angle = (item.heading || 0) * Math.PI / 180;
  const lonMetres = 111320 * Math.cos(item.lat * Math.PI / 180);
  const ring = [[x, y], [x + width, y], [x + width, y + length], [x, y + length]].map(([east, north]) => [
    item.lng + (east * Math.cos(angle) + north * Math.sin(angle)) / lonMetres,
    item.lat + (north * Math.cos(angle) - east * Math.sin(angle)) / 111320,
  ]);
  ring.push(ring[0]);
  return {type: "Feature", geometry: {type: "Polygon", coordinates: [ring]},
    properties: {base, top, color, itemId: item.id}};
}

function transportModels(items) {
  const features = items.flatMap(item => {
    const parts = item.type === "bike" ? [
      [-4, -2, 8, 4, 0, 0.2, "#b5b7a5"],
      [-4, -0.8, 1, 1.6, 0.2, 1.55, "#e3e17c"],
      ...[-2.5, -1.1, 0.3, 1.7, 3.1].map(x => [x, -1.1, 0.35, 2.2, 0.2, 1.1, "#a49c4a"]),
    ] : item.type === "stop" ? [
      [-0.28, -0.28, 0.56, 0.56, 0, 3.3, "#4a565e"],
      [-0.6, -0.32, 1.2, 0.64, 2.35, 3.35, "#96cfc1"],
      [-0.4, -0.38, 0.8, 0.76, 2.6, 2.94, "#eaf4f0"],
    ] : [
      [-1.35, -4.4, 2.7, 8.8, 0.2, 1.7, item.line === "紅線" ? "#c3dc89" : "#96caa4"],
      [-1.30, -4.15, 2.6, 8.3, 1.7, 2.7, "#3e5055"],
      [-1.25, -4.2, 2.5, 8.4, 2.7, 3.1, "#f7f0df"],
    ];
    return parts.map(part => transportBox(item, part));
  });
  return {type: "FeatureCollection", features};
}

function addCampusSignal(map) {
  if (map.getSource("campus-signal")) return;
  // Put the pole at the curb beside the four-way road junction.
  const signal = {id: "campus-signal", lng: 120.992753, lat: 24.793408, heading: 37};
  const parts = [
    [-0.19, -0.19, 0.38, 0.38, 0, 4.05, "#526166"],
    [-0.4, -0.31, 0.8, 0.62, 2.95, 4.64, "#343c3d"],
    [-0.26, -0.43, 0.52, 0.86, 4.05, 4.45, "#d45446"],
    [-0.26, -0.43, 0.52, 0.86, 3.59, 3.97, "#efb543"],
    [-0.26, -0.43, 0.52, 0.86, 3.12, 3.5, "#58a876"],
  ];
  map.addSource("campus-signal", {type: "geojson", data: {
    type: "FeatureCollection", features: parts.map(part => transportBox(signal, part.map((value, i) => i < 6 ? value * 1.45 : value))),
  }});
  map.addLayer({id: "campus-signal", type: "fill-extrusion", source: "campus-signal", minzoom: 16,
    paint: {"fill-extrusion-color": ["get", "color"], "fill-extrusion-base": ["get", "base"],
      "fill-extrusion-height": ["get", "top"]}});
}

function addTransportModels(state) {
  const {map} = state;
  const items = transportItems(state);
  for (const [id, moving] of [["campus-transport", false], ["campus-moving-buses", true]]) {
    if (map.getSource(id)) continue;
    const models = transportModels(items.filter(item => (item.type === "bus") === moving));
    map.addSource(id, {type: "geojson", data: models});
    map.addLayer({id, type: "fill-extrusion", source: id,
      paint: {"fill-extrusion-color": ["get", "color"], "fill-extrusion-base": ["get", "base"],
        "fill-extrusion-height": ["get", "top"]}});
    if (!state.transportClickAttached) {
      map.on("click", id, event => {
        const item = event.features?.[0]?.properties.itemId;
        if (item) openTransportPopup(state, item);
      });
    }
  }
  state.transportClickAttached = true;
}

function transportTitle(state, item) {
  const line = item.line ? translate(state, item.line) : "";
  if (item.type === "stop") return translate(state, "校巴站牌 · {0}{1}", translate(state, item.name), line ? translate(state, "（{0}）", line) : "");
  return item.type === "bike" ? `YouBike · ${translate(state, item.name)}` : translate(state, "校巴{0} · 估計位置", line);
}

function transportDetails(state, item) {
  const content = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = transportTitle(state, item);
  content.append(title);
  const details = item.type === "bike"
    ? item.can_rent == null
      ? [translate(state, "暫無即時站況")]
      : [translate(state, "{0} 輛可借 · {1} 格可還", item.can_rent, item.can_return),
        `${item.updated_at} · ${item.source}`]
    : item.type === "stop"
      ? [translate(state, "校園公車停靠站。發車資訊可到通勤頁查看。")]
      : [translate(state, "{0} 自{1}發車 · 下一站 {2}", item.departure, translate(state, item.origin), translate(state, item.next_stop)),
        translate(state, "依班表與道路距離推算，非 GPS 即時位置")];
  for (const text of details) {
    const row = document.createElement("div");
    row.textContent = text;
    content.append(row);
  }
  return content;
}

function transportButton(state, item, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `transport-marker ${item.type}${item.line === "紅線" ? " is-red" : ""}`;
  button.title = transportTitle(state, item);
  button.setAttribute("aria-label", button.title);
  button.addEventListener("click", event => {
    event.stopPropagation();
    onClick();
  });
  return button;
}

function openTransportPopup(state, id) {
  const item = transportItems(state).find(entry => entry.id === id);
  if (!item) return;
  state.transportPopup?.remove();
  state.transportPopup = new state.lib.Popup({offset: 25})
    .setLngLat([item.lng, item.lat]).setDOMContent(transportDetails(state, item)).addTo(state.map);
  state.transportSelection = id;
  state.transportDetailsSignature = transportDetailsSignature(item);
}

function transportDetailsSignature(item) {
  return JSON.stringify([item.id, item.next_stop, item.can_rent, item.can_return, item.updated_at]);
}

function updateTransport(state) {
  const items = transportItems(state);
  const signature = JSON.stringify(items);
  if (state.transportSignature === signature) return;
  state.transportSignature = signature;
  const stationary = items.filter(item => item.type !== "bus");
  const staticSignature = JSON.stringify(stationary);
  if (state.staticTransportSignature !== staticSignature) {
    state.staticTransportSignature = staticSignature;
    state.map.getSource("campus-transport")?.setData(transportModels(stationary));
  }
  state.map.getSource("campus-moving-buses")?.setData(transportModels(state.movingBuses));
  const existing = state.transportMarkers;
  const ids = new Set(items.map(item => item.id));
  for (const [id, marker] of existing) {
    if (!ids.has(id)) {
      marker.remove();
      existing.delete(id);
    }
  }
  for (const item of items) {
    if (!existing.has(item.id)) {
      const button = transportButton(state, item, () => openTransportPopup(state, item.id));
      existing.set(item.id, new state.lib.Marker({element: button, anchor: "bottom", offset: [0, -4]})
        .setLngLat([item.lng, item.lat]).addTo(state.map));
    } else {
      const marker = existing.get(item.id);
      const current = marker.getLngLat();
      if (current.lng !== item.lng || current.lat !== item.lat) marker.setLngLat([item.lng, item.lat]);
    }
  }
  if (state.transportPopup?.isOpen()) {
    const selected = items.find(item => item.id === state.transportSelection);
    if (selected) {
      state.transportPopup.setLngLat([selected.lng, selected.lat]);
      const detailsSignature = transportDetailsSignature(selected);
      if (state.transportDetailsSignature !== detailsSignature) {
        state.transportDetailsSignature = detailsSignature;
        state.transportPopup.setDOMContent(transportDetails(state, selected));
      }
    } else {
      state.transportPopup.remove();
    }
  }
}

function addLandmarks(state) {
  if (state.landmarkMarkers) return;
  state.landmarkMarkers = LANDMARKS.map(landmark => {
    const place = state.mapData.labels.find(item => item.name === landmark.name);
    const lon = place?.lon ?? landmark.lon;
    const lat = place?.lat ?? landmark.lat;
    if (lon == null || lat == null) return null;
    const element = document.createElement("button");
    element.type = "button";
    element.className = `landmark-marker ${landmark.kind}`;
    const label = translate(state, landmark.name);
    element.textContent = label;
    element.setAttribute("aria-label", translate(state, "查看{0}介紹", label));
    element.addEventListener("click", event => {
      event.stopPropagation();
      const content = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = label;
      const description = document.createElement("p");
      description.textContent = translate(state, landmark.description);
      const source = document.createElement("a");
      source.href = landmark.source;
      source.target = "_blank";
      source.rel = "noopener noreferrer";
      source.textContent = translate(state, "清華官方圖片與介紹 ↗");
      content.append(title);
      if (landmark.photo) {
        const photo = document.createElement("img");
        photo.src = landmark.photo;
        photo.alt = translate(state, "{0}照片", label);
        photo.loading = "lazy";
        photo.className = "landmark-photo";
        const credit = document.createElement("a");
        credit.href = landmark.photoPage;
        credit.target = "_blank";
        credit.rel = "noopener noreferrer";
        credit.className = "landmark-credit";
        credit.textContent = translate(state, "照片：{0}", landmark.author);
        const license = document.createElement("a");
        license.href = "https://creativecommons.org/licenses/by-sa/4.0/";
        license.target = "_blank";
        license.rel = "noopener noreferrer";
        license.className = "landmark-credit";
        license.textContent = "CC BY-SA 4.0";
        content.append(photo, credit, document.createTextNode(" · "), license);
      }
      content.append(description, source);
      state.landmarkPopup?.remove();
      state.landmarkPopup = new state.lib.Popup({offset: 18}).setLngLat([lon, lat]).setDOMContent(content).addTo(state.map);
    });
    return new state.lib.Marker({element, anchor: "bottom", pitchAlignment: "viewport"})
      .setLngLat([lon, lat]).addTo(state.map);
  }).filter(Boolean);
}

function updateLabels(state) {
  const signature = JSON.stringify(state.mapData.labels);
  if (signature === state.labelSignature) {
    layoutLabels(state);
    return;
  }
  for (const {marker} of state.labelMarkers) marker.remove();
  state.labelSignature = signature;
  state.labelMarkers = state.mapData.labels.filter(place =>
    place.name !== state.mapData.construction_name && !LANDMARKS.some(landmark => landmark.name === place.name)
  ).map((place) => {
    const element = document.createElement("div");
    element.className = `building-label${place.priority > 0 ? " is-key" : ""}`;
    element.textContent = state.data.messages?.[place.name] || place.display_name;
    element.setAttribute("aria-label", translate(state, place.name));
    const marker = new state.lib.Marker({element, anchor: "center", pitchAlignment: "viewport"})
      .setLngLat([place.lon, place.lat]).addTo(state.map);
    return {marker, element, place};
  });
  layoutLabels(state);
}

function layoutLabels(state) {
  const map = state.map;
  if (!map) return;
  const width = map.getContainer().clientWidth;
  const height = map.getContainer().clientHeight;
  const compact = state.data.density !== "完整";
  const maxCount = compact ? (width < 600 ? 15 : 24) : (width < 600 ? 27 : 45);
  const accepted = [];
  const ordered = [...state.labelMarkers].sort((a, b) => b.place.priority - a.place.priority);
  for (const {element} of ordered) element.hidden = true;
  if (state.data.density === "關閉") return;
  for (const entry of ordered) {
    const {element, place} = entry;
    const point = map.project([place.lon, place.lat]);
    if (point.x < 12 || point.x > width - 12 || point.y < 12 || point.y > height - 12) continue;
    const labelWidth = Math.max(34, element.textContent.length * (place.priority > 0 ? 12 : 11) + 10);
    const rect = {left: point.x - labelWidth / 2 - 5, right: point.x + labelWidth / 2 + 5,
      top: point.y - 11, bottom: point.y + 11};
    if (accepted.some(other => rect.left < other.right && rect.right > other.left && rect.top < other.bottom && rect.bottom > other.top)) continue;
    accepted.push(rect);
    element.hidden = false;
    if (accepted.length >= maxCount) break;
  }
}

// 超過兩分鐘沒更新，代表對方已關掉 App：改成顯示「多久前在這裡」，時間會一直累加到他下次開啟
const STALE_SECONDS = 120;

function timeAgo(state, seconds) {
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return tr(state, "{0} 分鐘前", Math.max(1, minutes));
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return tr(state, "{0} 小時前", hours);
  return tr(state, "{0} 天前", Math.floor(hours / 24));
}

function isStale(person) {
  return !person.is_me && (person.age || 0) >= STALE_SECONDS;
}

// 「在線」只代表有分享位置，不另外顯示；其他狀態（上課、休息、自訂）顯示在名字下方
function personActivity(state, person) {
  if (isStale(person)) return tr(state, "{0}在這裡", timeAgo(state, person.age));
  const activity = (person.activity || "").trim();
  return activity && activity !== "在線" ? tr(state, activity) : "";
}

function personMarker(state, person) {
  const element = document.createElement(person.is_me ? "div" : "button");
  if (!person.is_me) element.type = "button";
  element.className = `person-marker${person.is_me ? " is-me" : ""}${isStale(person) ? " is-stale" : ""}`;
  element.title = `${person.name} · ${tr(state, person.activity || "在線")}`;
  element.setAttribute("aria-label", element.title);

  const avatar = document.createElement("span");
  avatar.className = "person-avatar";
  avatar.textContent = person.name[0] || "?";
  if (person.avatar) {
    const image = document.createElement("img");
    image.alt = "";
    image.src = person.avatar;
    avatar.append(image);
  }
  const name = document.createElement("span");
  name.className = "person-name";
  name.textContent = person.name;
  const activity = personActivity(state, person);
  if (activity) {
    const text = document.createElement("span");
    text.className = "person-text";
    const status = document.createElement("span");
    status.className = "person-activity";
    status.textContent = activity;
    text.append(name, status);
    element.append(avatar, text);
  } else {
    element.append(avatar, name);
  }
  if (!person.is_me) element.addEventListener("click", event => {
    event.stopPropagation();
    state.setTriggerValue("friend", person.id);
  });
  return element;
}

function updatePeople(state) {
  const signature = JSON.stringify(state.data.people);
  if (signature === state.peopleSignature) return;
  for (const marker of state.peopleMarkers) marker.remove();
  state.peopleSignature = signature;
  state.peopleMarkers = state.data.people.map((person) => {
    const element = personMarker(state, person);
    return new state.lib.Marker({element, anchor: "center"})
      .setLngLat([person.lon, person.lat]).addTo(state.map);
  });
}

function attachBuildingPopup(state) {
  state.map.on("click", "campus-buildings-3d", (event) => {
    const feature = event.features && event.features[0];
    if (!feature) return;
    const props = feature.properties;
    let people = [];
    try {people = JSON.parse(props.occupants);} catch {people = [];}
    if (!Array.isArray(people)) people = [];
    // 有名字的建築：交給 App 顯示地點卡片（名稱、裡面的好友、導航）
    if (props.name && props.name !== "校園建築" && state.setTriggerValue) {
      state.buildingPopup?.remove();
      state.setTriggerValue("place", {name: props.name, lon: event.lngLat.lng, lat: event.lngLat.lat,
        people: people.map(([name, activity]) => ({name, activity}))});
      return;
    }
    // 沒有名字的建築：有好友在裡面才跳小視窗
    if (!people.length) return;
    const content = document.createElement("div");
    content.className = "building-popup";
    const name = document.createElement("strong");
    name.textContent = tr(state, props.name);
    content.append(name);
    for (const [person, activity] of people) {
      const row = document.createElement("div");
      row.textContent = activity ? `${person} · ${activity}` : person;
      content.append(row);
    }
    state.buildingPopup?.remove();
    state.buildingPopup = new state.lib.Popup({offset: 12}).setLngLat(event.lngLat).setDOMContent(content).addTo(state.map);
  });
  state.map.on("mouseenter", "campus-buildings-3d", () => {state.map.getCanvas().style.cursor = "pointer";});
  state.map.on("mouseleave", "campus-buildings-3d", () => {state.map.getCanvas().style.cursor = "";});
}

function previewScale(state, width, height) {
  return state.previewZoom * Math.max(width / 0.0088, height / 0.0074);
}

function drawCampusPreview(state) {
  const preview = state.preview;
  if (preview.hidden) return;
  const canvas = preview.querySelector("canvas");
  const {clientWidth: width, clientHeight: height} = preview;
  if (!width || !height) return;
  const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * pixelRatio);
  canvas.height = Math.round(height * pixelRatio);
  const context = canvas.getContext("2d");
  if (!context) return;
  const map = state.mapData;
  const reference = state.previewCenter;
  const scale = previewScale(state, width, height);
  const project = ([lon, lat]) => [
    width / 2 + (lon - reference[0]) * 0.908 * scale,
    height / 2 - (lat - reference[1]) * scale,
  ];
  context.scale(pixelRatio, pixelRatio);
  context.fillStyle = MAP_BACKGROUND;
  context.fillRect(0, 0, width, height);
  const trace = (points) => {
    points.forEach((point, index) => {
      const [x, y] = project(point);
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
  };
  const fill = (rings, color) => {
    context.beginPath();
    for (const ring of rings) {
      trace(ring);
      context.closePath();
    }
    context.fillStyle = color;
    context.fill("evenodd");
  };
  for (const feature of state.surroundings?.features || []) {
    if (feature.geometry.type === "MultiPolygon") {
      for (const polygon of feature.geometry.coordinates) {
        fill(polygon, feature.properties.kind === "water" ? "#abc6c2" : "#c6d3b3");
      }
    }
  }
  for (const feature of state.surroundings?.features || []) {
    if (feature.geometry.type !== "MultiLineString") continue;
    const main = feature.properties.kind === "main";
    context.beginPath();
    for (const line of feature.geometry.coordinates) trace(line);
    context.strokeStyle = feature.properties.kind === "stream" ? "#a0bdb9" : main ? "#f8edd3" : "#fbfaf4";
    context.lineWidth = main ? 2 : 0.85;
    context.stroke();
  }
  const {ground, sports} = map.preview;
  for (const feature of map.boundary.features) fill(feature.geometry.coordinates, ground.campus);
  for (const feature of map.ground.features) {
    fill(feature.geometry.coordinates, ground[feature.properties.kind] || ground.open);
  }
  for (const road of map.roads.features) {
    context.beginPath();
    trace(road.geometry.coordinates);
    context.lineWidth = road.properties.class === "street" ? 2 : 1;
    context.strokeStyle = "#fffdf1";
    context.stroke();
  }
  for (const {geometry, properties: {kind}} of map.sports.features) {
    if (geometry.type === "Polygon") {
      fill(geometry.coordinates, sports[kind]);
    } else {
      context.beginPath();
      for (const lane of geometry.coordinates) trace(lane);
      context.strokeStyle = sports[kind];
      context.lineWidth = 0.65;
      context.stroke();
    }
  }
  for (const building of state.buildingData.features) {
    fill(building.geometry.coordinates, building.properties.color);
  }
  const site = map.construction?.features[0];
  if (site) fill(site.geometry.coordinates, site.properties.color);
  for (const [index, point] of map.trees.entries()) {
    const [x, y] = project(point);
    context.beginPath();
    context.arc(x, y, 1.6 + index % 3 / 2, 0, Math.PI * 2);
    context.fillStyle = index % 3 ? "#6f9e78" : "#d4cc72";
    context.fill();
  }
  context.font = "600 11px system-ui";
  context.textAlign = "center";
  context.lineWidth = 2;
  context.strokeStyle = "#f6f4e6";
  context.fillStyle = "#254237";
  for (const landmark of LANDMARKS) {
    const place = map.labels.find(item => item.name === landmark.name) || landmark;
    if (place.lon == null || place.lat == null) continue;
    const [x, y] = project([place.lon, place.lat]);
    const label = translate(state, place.name);
    context.strokeText(label, x, y);
    context.fillText(label, x, y);
  }
  const markers = preview.querySelector(".campus-preview-people");
  markers.replaceChildren(...state.data.people.flatMap(person => {
    const [x, y] = project([person.lon, person.lat]);
    if (x < 0 || x > width || y < 0 || y > height) return [];
    const marker = personMarker(state, person);
    marker.style.left = `${x}px`;
    marker.style.top = `${y}px`;
    return [marker];
  }));
  const construction = map.construction_position;
  if (construction) {
    const [x, y] = project(construction);
    const sign = constructionSign(state);
    sign.style.left = `${x}px`;
    sign.style.top = `${y}px`;
    markers.append(sign);
  }
  if (state.localPosition) {
    const [x, y] = project(state.localPosition);
    const dot = locationDot(state);
    dot.style.left = `${x}px`;
    dot.style.top = `${y}px`;
    markers.append(dot);
  }
  const transport = transportItems(state);
  const panel = preview.querySelector(".transport-preview-card");
  for (const item of transport) {
    const [x, y] = project([item.lng, item.lat]);
    if (x < 0 || x > width || y < 0 || y > height) continue;
    const marker = transportButton(state, item, () => {
      state.previewTransportSelection = item.id;
      drawCampusPreview(state);
    });
    marker.style.left = `${x}px`;
    marker.style.top = `${y}px`;
    markers.append(marker);
  }
  const selected = transport.find(item => item.id === state.previewTransportSelection);
  panel.hidden = !selected;
  if (selected) {
    const close = document.createElement("button");
    close.type = "button";
    close.textContent = translate(state, "關閉");
    close.onclick = () => {
      state.previewTransportSelection = null;
      panel.hidden = true;
    };
    panel.replaceChildren(transportDetails(state, selected), close);
  }
}

const MAP_BOUNDS = [[120.967, 24.774], [121.017, 24.813]];
const CAMPUS_CENTER = [120.994, 24.793];
const LOCAL_ASSETS = new URL("app/static/", window.location.href);
let libraryPromise;
let surroundingsPromise;

function loadSurroundings() {
  surroundingsPromise ??= fetch(new URL("campus_surroundings.json", LOCAL_ASSETS))
    .then(response => response.ok ? response.json() : null).catch(() => null);
  return surroundingsPromise;
}
function loadMapLibre() {
  if (!libraryPromise) {
    libraryPromise = import(new URL("maplibre-gl-6.19.0.mjs", LOCAL_ASSETS).href);
  }
  return libraryPromise;
}

function locationDot(state) {
  const dot = document.createElement("div");
  dot.className = "campus-location-dot";
  dot.setAttribute("aria-label", translate(state, "我的位置"));
  return dot;
}

function syncLocationDot(state) {
  // 地圖上已經有自己的頭像時就不再畫藍點，避免重疊
  if ((state.data.people || []).some(person => person.is_me)) {
    state.locationMarker?.remove();
    state.locationMarker = null;
    return;
  }
  if (!state.map || !state.localPosition) return;
  if (!state.locationMarker) {
    state.locationMarker = new state.lib.Marker({element: locationDot(state)}).setLngLat(state.localPosition).addTo(state.map);
    return;
  }
  state.locationMarker.setLngLat(state.localPosition);
}

// 搜尋結果：飛過去並插上一根針；data.focus 換成 null 就拿掉
function updateFocus(state) {
  const focus = state.data.focus;
  const key = focus ? `${focus.key}` : "";
  if (key === state.focusKey) return;
  state.focusKey = key;
  if (!focus) {
    state.focusMarker?.remove();
    state.focusMarker = null;
    return;
  }
  state.manualMapView = true;
  state.previewCenter = [focus.lon, focus.lat];
  state.previewZoom = Math.max(state.previewZoom, 1.55);
  if (!state.map) return;
  if (!state.focusMarker) {
    const pin = document.createElement("div");
    pin.className = "campus-focus-pin";
    pin.setAttribute("aria-hidden", "true");
    state.focusMarker = new state.lib.Marker({element: pin, anchor: "bottom"});
  }
  state.focusMarker.setLngLat([focus.lon, focus.lat]).addTo(state.map);
  state.map.easeTo({center: [focus.lon, focus.lat], zoom: Math.max(17.3, state.map.getZoom()), duration: 650});
}

// App 內導航：data.route 有路線就畫出來並把畫面縮放到整條路線；換成 null 就拿掉
function updateRoute(state, force = false) {
  const route = state.data.route;
  const key = route ? String(route.key) : "";
  // 同一次導航中邊走邊重新規劃時 key 不變、路線會更新：只換線，不重新縮放畫面
  if (!state.map || (!force && key === state.routeKey && route?.path === state.routePath)) return;
  const map = state.map;
  const isNew = key !== state.routeKey;
  state.routeKey = key;
  state.routePath = route?.path;
  const data = {type: "FeatureCollection", features: route ? [{type: "Feature", properties: {},
    geometry: {type: "LineString", coordinates: route.path}}] : []};
  if (!map.getSource("nav-route")) {
    if (!map.isStyleLoaded()) return;
    map.addSource("nav-route", {type: "geojson", data});
    map.addLayer({id: "nav-route-casing", type: "line", source: "nav-route",
      layout: {"line-join": "round", "line-cap": "round"}, paint: {"line-color": "#ffffff", "line-width": 10, "line-opacity": 0.95}});
    map.addLayer({id: "nav-route-line", type: "line", source: "nav-route",
      layout: {"line-join": "round", "line-cap": "round"}, paint: {"line-color": "#3f7a63", "line-width": 6}});
  } else {
    map.getSource("nav-route").setData(data);
  }
  if (route && isNew) {
    const lons = route.path.map(point => point[0]);
    const lats = route.path.map(point => point[1]);
    state.manualMapView = true;
    map.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]],
      {padding: {top: 120, bottom: 240, left: 48, right: 48}, maxZoom: 18, duration: 700});
  }
}

function resetToCampus(state) {
  state.localPosition = null;
  state.locationMarker?.remove();
  state.locationMarker = null;
  state.previewCenter = CAMPUS_CENTER;
  state.previewZoom = 1;
  drawCampusPreview(state);
  state.map?.easeTo({center: CAMPUS_CENTER, zoom: 16.5, duration: 400});
}

function attachPreviewPan(state) {
  const canvas = state.preview.querySelector("canvas");
  let drag;
  canvas.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0) return;
    drag = {id: event.pointerId, x: event.clientX, y: event.clientY, center: state.previewCenter};
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    state.manualMapView = true;
    const scale = previewScale(state, canvas.clientWidth, canvas.clientHeight);
    const [[west, south], [east, north]] = MAP_BOUNDS;
    const lon = drag.center[0] - (event.clientX - drag.x) / (scale * 0.908);
    const lat = drag.center[1] + (event.clientY - drag.y) / scale;
    state.previewCenter = [Math.max(west, Math.min(east, lon)), Math.max(south, Math.min(north, lat))];
    if (state.map) state.map.jumpTo({center: state.previewCenter});
    drawCampusPreview(state);
  });
  canvas.addEventListener("lostpointercapture", () => { drag = null; });
}

function attachLocateButton(state, parentElement) {
  const button = parentElement.querySelector(".campus-locate");
  const status = parentElement.querySelector(".campus-location-status");
  let messageTimer;
  const showMessage = (message, temporary = true) => {
    clearTimeout(messageTimer);
    status.textContent = message;
    status.hidden = false;
    if (temporary) messageTimer = setTimeout(() => { status.hidden = true; }, 5000);
  };
  // 沒有分享狀態也能定位：位置只畫在自己的地圖上，不會傳給伺服器
  button.addEventListener("click", () => {
    state.manualMapView = true;
    if (!navigator.geolocation || !window.isSecureContext) {
      showMessage(translate(state, "請用 HTTPS 開啟網站以使用定位"));
      resetToCampus(state);
      return;
    }
    button.disabled = true;
    showMessage(translate(state, "正在取得位置…"), false);
    navigator.geolocation.getCurrentPosition(({coords}) => {
      button.disabled = false;
      const {longitude: lon, latitude: lat} = coords;
      const [[west, south], [east, north]] = MAP_BOUNDS;
      if (lon < west || lon > east || lat < south || lat > north) {
        showMessage(translate(state, "你目前在地圖範圍外"));
        return;
      }
      status.hidden = true;
      state.localPosition = [lon, lat];
      state.previewCenter = state.localPosition;
      state.previewZoom = 1.55;
      drawCampusPreview(state);
      if (state.map) {
        syncLocationDot(state);
        state.map.easeTo({center: state.localPosition, zoom: Math.max(17, state.map.getZoom()), duration: 450});
      }
    }, error => {
      button.disabled = false;
      if (error.code === 1) resetToCampus(state);
      showMessage(translate(state, error.code === 1 ? "請允許瀏覽器使用位置" : "目前無法取得位置，請再試一次"));
    }, {maximumAge: 15000, timeout: 10000});
  });
}

function watchMapSize(state, host) {
  const ownerWindow = host.ownerDocument.defaultView;
  if (!ownerWindow) return;
  // MapLibre watches its own canvas size. This observer is only for the flat preview.
  const resize = () => drawCampusPreview(state);
  ownerWindow.requestAnimationFrame(resize);
  try {
    const observer = new ownerWindow.ResizeObserver(resize);
    observer.observe(host);
    return () => observer.disconnect();
  } catch (error) {
    // An observer rejected by an embedded browser must not stop map rendering.
    console.warn("Campus map resize observer unavailable", error);
    ownerWindow.addEventListener("resize", resize);
    return () => ownerWindow.removeEventListener("resize", resize);
  }
}

function refreshMapTranslations(state) {
  // Geometry and people may be unchanged when only the language changes.
  // Invalidate their display caches so old labels cannot remain on the map.
  state.labelSignature = null;
  state.peopleSignature = null;
  state.occupancySignature = null;
  state.transportSignature = null;
  state.transportDetailsSignature = null;
  for (const marker of state.transportMarkers.values()) marker.remove();
  state.transportMarkers.clear();
  for (const marker of state.landmarkMarkers || []) marker.remove();
  state.landmarkMarkers = null;
  state.landmarkPopup?.remove();
  state.buildingPopup?.remove();
  if (state.constructionMarker) {
    state.constructionMarker.getElement().querySelector("strong").textContent = tr(state, CONSTRUCTION_SLOGAN);
  }
  const locate = state.host.querySelector(".campus-locate");
  if (locate) {
    locate.title = tr(state, "定位我的位置");
    locate.setAttribute("aria-label", locate.title);
  }
  const status = state.preview.querySelector(".campus-preview-status");
  if (status) status.textContent = tr(state, state.previewStatus || "2D 校園地圖 · 3D 載入中");
}

export default function({data, parentElement, setTriggerValue, compactAttribution = true}) {
  const host = parentElement.querySelector(".campus-map-root");
  const container = host?.querySelector(".campus-map");
  const preview = host?.querySelector(".campus-preview");
  const status = preview?.querySelector(".campus-preview-status");
  if (!container || !preview || !status) return;

  let state = parentElement.__campusMapState;
  if (state && state.host !== host) {
    state.dispose();
    state = null;
  }
  if (state) {
    const previousMode = state.data.center_mode;
    const languageChanged = state.data.messages !== data.messages;
    state.data = data;
    if (languageChanged) refreshMapTranslations(state);
    state.setTriggerValue = setTriggerValue;
    refreshBusAnimation(state);
    const modeChanged = previousMode !== data.center_mode;
    if (modeChanged && data.center_mode === "campus" && !state.localPosition) {
      resetToCampus(state);
    } else if (data.center_mode === "device" && data.center) {
      // 分享狀態時 App 持續取得位置：同步更新自己的藍點
      state.localPosition = [data.center.lon, data.center.lat];
      syncLocationDot(state);
      if (modeChanged && !state.manualMapView) {
        state.previewCenter = state.localPosition;
        state.map?.easeTo({center: state.previewCenter, duration: 400});
      }
    }
    updateBuildingOccupancy(state);
    updateFocus(state);
    updateRoute(state);
    drawCampusPreview(state);
    if (state.map) {
      if (state.styleChoice !== data.style) {
        state.styleChoice = data.style;
        state.onlineStyleFailed = false;
        state.map.setStyle(styleFor(data.style));
      }
      updateLabels(state);
      if (languageChanged) addLandmarks(state);
      updatePeople(state);
      updateTransport(state);
      syncLocationDot(state);
    }
    return state.dispose;
  }
  state = {data, setTriggerValue, map: null, lib: null, host, preview, mapData: CAMPUS_MAP_DATA,
    compact: window.matchMedia("(max-width: 719px)").matches,
    previewCenter: [data.center.lon, data.center.lat], previewZoom: 1,
    labelMarkers: [], peopleMarkers: [], transportMarkers: new Map(), movingBuses: [], styleChoice: data.style, onlineStyleFailed: false};
  parentElement.__campusMapState = state;
  status.textContent = translate(state, "2D 校園地圖 · 3D 載入中");
  preview.querySelector("canvas").setAttribute("aria-label", translate(state, "清華大學校園平面地圖"));
  const locate = host.querySelector(".campus-locate");
  locate.title = translate(state, "定位我的位置");
  locate.setAttribute("aria-label", locate.title);
  attachLocateButton(state, parentElement);
  attachPreviewPan(state);
  updateBuildingOccupancy(state);
  refreshBusAnimation(state);
  drawCampusPreview(state);
  loadSurroundings().then(surroundings => {
    if (!surroundings || parentElement.__campusMapState !== state) return;
    state.surroundings = surroundings;
    addSurroundings(state);
    drawCampusPreview(state);
  });
  const stopWatching = watchMapSize(state, host);
  const showPreview = (message) => {
    state.previewStatus = message;
    status.textContent = tr(state, message);
    preview.hidden = false;
    container.classList.add("is-loading");
    drawCampusPreview(state);
  };
  const startupTimer = setTimeout(() => showPreview("3D 載入較久 · 可繼續使用 2D 地圖"), 9000);
  loadMapLibre().then(lib => {
    if (!host.isConnected || parentElement.__campusMapState !== state) return;
    state.lib = lib;
    lib.setWorkerUrl(new URL("maplibre-gl-worker.mjs", LOCAL_ASSETS).href);
    if (state.compact) lib.setWorkerCount(1);
    const map = new lib.Map({
      container,
      style: styleFor(state.data.style),
      center: state.previewCenter,
      zoom: state.localPosition ? 17 : 16.5,
      pitch: state.compact ? 37 : 48,
      pixelRatio: state.compact ? Math.min(window.devicePixelRatio || 1, 1.5) : undefined,
      bearing: -18,
      minZoom: 13.5,
      maxZoom: 19,
      maxBounds: MAP_BOUNDS,
      locale: {
        "NavigationControl.ZoomIn": translate(state, "放大"),
        "NavigationControl.ZoomOut": translate(state, "縮小"),
        "NavigationControl.ResetBearing": translate(state, "將地圖轉回正北"),
        "AttributionControl.ToggleAttribution": translate(state, "切換地圖資料來源"),
        "AttributionControl.MapFeedback": translate(state, "地圖意見回饋"),
        "Popup.Close": translate(state, "關閉"),
      },
      attributionControl: {compact: compactAttribution},
    });
    state.map = map;
    const detailsUrl = new URL("./campus-map-details.json", import.meta.url);
    if (state.compact) detailsUrl.searchParams.set("compact", "1");
    fetch(detailsUrl).then(response => {
      if (!response.ok) throw new Error("Campus geometry unavailable");
      return response.json();
    }).then(details => {
      if (parentElement.__campusMapState !== state) return;
      state.details = details;
      addDetails(state);
    }).catch(error => console.warn("Campus geometry unavailable", error));
    // 地圖資料來源只留一個預設收起的 ⓘ 按鈕，點了才展開。
    map.on("load", () => parentElement.querySelector(".maplibregl-ctrl-attrib")?.removeAttribute("open"));
    map.on("dragstart", () => { state.manualMapView = true; });
    map.on("zoomstart", event => { if (event.originalEvent) state.manualMapView = true; });
    map.addControl(new lib.NavigationControl({showCompass: true, showZoom: !state.compact}), "top-right");
    map.on("style.load", () => {
      map.setLight(SOFT_LIGHT);
      for (const layer of map.getStyle().layers) {
        if (layer.type === "fill-extrusion" && !layer.id.startsWith("campus-")) map.removeLayer(layer.id);
      }
      addScenery(state);
      addSurroundings(state);
      addBuildings(state);
      addDetails(state);
      addConstructionSite(state);
      addTransportModels(state);
      addCampusSignal(map);
      addCampusTerrain(state);
      // 換底圖樣式會清掉所有圖層，導航路線要重畫（畫面不必再縮放一次）
      updateRoute(state, true);
      if (!state.popupAttached) {
        attachBuildingPopup(state);
        state.popupAttached = true;
      }
      layoutLabels(state);
    });
    map.on("load", () => {
      updateLabels(state);
      addLandmarks(state);
      updatePeople(state);
      updateTransport(state);
      syncLocationDot(state);
      updateFocus(state);
      updateRoute(state, true);
      map.resize();
    });
    map.on("render", () => {
      if (preview.hidden || !map.getSource("campus-buildings") ||
          !map.isSourceLoaded("campus-buildings") || !map.areTilesLoaded()) return;
      clearTimeout(startupTimer);
      container.classList.remove("is-loading");
      preview.hidden = true;
    });
    map.on("webglcontextlost", () => showPreview("3D 地圖暫停 · 平面地圖"));
    map.on("idle", () => alignArchitecture(state));
    map.on("moveend", () => layoutLabels(state));
    map.on("zoomend", () => layoutLabels(state));
    map.on("error", (event) => {
      if (event.error && !state.map.getSource("campus-buildings") && STYLES[state.styleChoice] && !state.onlineStyleFailed) {
        state.onlineStyleFailed = true;
        state.map.setStyle(LOCAL_STYLE);
      }
    });
  }).catch((error) => {
    if (parentElement.__campusMapState !== state) return;
    console.error("Campus map initialization failed", error);
    clearTimeout(startupTimer);
    showPreview("3D 地圖無法啟動 · 平面地圖");
  });
  state.dispose = () => {
    clearInterval(state.busTimer);
    clearTimeout(startupTimer);
    stopWatching?.();
    state.map?.remove();
    state.map = null;
    if (parentElement.__campusMapState === state) delete parentElement.__campusMapState;
  };
  return state.dispose;
}
