const STYLES = {
  "街道細節": "https://tiles.openfreemap.org/styles/liberty",
  "夜間": "https://tiles.openfreemap.org/styles/dark",
};
const LANDMARKS = [
  {name: "成功湖", lon: 120.995526, lat: 24.79355, kind: "lake",
    description: "清華代表性的湖畔景觀，設有環湖步道與進步碼頭。",
    source: "https://www.lib.nthu.edu.tw/events/2023/scenery/",
    photo: "https://thumb.wikimedia.org/wikipedia/commons/thumb/8/87/Cheng_Kung_Lake_%E6%88%90%E5%8A%9F%E6%B9%96_2026-11-18.jpg/330px-Cheng_Kung_Lake_%E6%88%90%E5%8A%9F%E6%B9%96_2026-11-18.jpg",
    photoPage: "https://commons.wikimedia.org/wiki/File:Cheng_Kung_Lake_%E6%88%90%E5%8A%9F%E6%B9%96_2026-11-18.jpg",
    author: "T Gordon Cheng"},
  {name: "大禮堂", kind: "building", description: "清華歷史建築，校方保存外觀並規劃為君山音樂廳。",
    source: "https://www.lib.nthu.edu.tw/events/2022/architecture/concerthall.html"},
  {name: "總圖書館", kind: "building", description: "位於學習資源中心旺宏館的校本部圖書館。",
    source: "https://www.lib.nthu.edu.tw/",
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
const LOCAL_STYLE = {version: 8, sources: {}, layers: [{id: "background", type: "background", paint: {"background-color": "#a7b99e"}}]};

function styleFor(choice) {
  return STYLES[choice] || LOCAL_STYLE;
}

function pointInPolygon(lon, lat, polygon) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i];
    const [xj, yj] = polygon[j];
    if ((yi > lat) !== (yj > lat) && lon < (xj - xi) * (lat - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function updateBuildingOccupancy(state) {
  const signature = JSON.stringify(state.data.people);
  if (signature === state.occupancySignature && state.buildingData) return;
  const features = state.mapData.buildings.features.map(feature => ({
    ...feature, properties: {
      ...feature.properties,
      color: feature.properties.campus
        ? ({"總圖書館": "#aabcb8", "台達館": "#c5d2d0", "大禮堂": "#e8d8c0", "名人堂": "#c9aa91"}[feature.properties.name] || "#eee9dc")
        : "#d8ddd4",
      roof_color: ({"總圖書館": "#647c80", "台達館": "#738b90", "大禮堂": "#b8a58e", "名人堂": "#8f7568"}[feature.properties.name] || "#d9d8cb"),
      height: feature.properties.campus
        ? Math.max(10.8, Math.min(36, feature.properties.height * 1.45))
        : 0,
    },
  }));
  for (const person of state.data.people) {
    for (const feature of features) {
      const [west, south, east, north] = feature.properties.bbox;
      if (person.lon < west || person.lon > east || person.lat < south || person.lat > north) continue;
      if (!pointInPolygon(person.lon, person.lat, feature.geometry.coordinates[0])) continue;
      const props = feature.properties;
      props.occupants = props.occupants === "無人" ? person.name : `${props.occupants}、${person.name}`;
      if (props.campus) props.color = "#c3a37b";
      break;
    }
  }
  state.buildingData = {type: "FeatureCollection", features};
  state.occupancySignature = signature;
  if (state.map && state.map.getSource("campus-buildings")) {
    state.map.getSource("campus-buildings").setData(state.buildingData);
  }
}

function addScenery(state) {
  const map = state.map;
  if (map.getSource("campus-ground")) return;
  const boundary = {type: "FeatureCollection", features: state.mapData.boundary.map(ring => ({
    type: "Feature", geometry: {type: "Polygon", coordinates: [ring]}, properties: {},
  }))};
  map.addSource("campus-boundary", {type: "geojson", data: boundary});
  map.addLayer({id: "campus-floor", type: "fill", source: "campus-boundary",
    paint: {"fill-color": "#bccbac", "fill-opacity": 0.94}});
  map.addSource("campus-ground", {type: "geojson", data: state.mapData.ground});
  map.addLayer({id: "campus-landscape", type: "fill", source: "campus-ground",
    paint: {"fill-color": ["match", ["get", "kind"], "water", "#9fb9ae", "wood", "#728b6c", "grass", "#b5c9a1", "#c1c9a7"], "fill-opacity": 0.86}});
  map.addSource("campus-roads", {type: "geojson", data: state.mapData.roads});
  map.addLayer({id: "campus-street-casing", type: "line", source: "campus-roads",
    filter: ["==", ["get", "class"], "street"], paint: {"line-color": "#b8b9a8", "line-width": ["interpolate", ["linear"], ["zoom"], 14, 2, 18, 10]}});
  map.addLayer({id: "campus-streets", type: "line", source: "campus-roads",
    filter: ["==", ["get", "class"], "street"], paint: {"line-color": "#e6e4d9", "line-width": ["interpolate", ["linear"], ["zoom"], 14, 1, 18, 8]}});
  map.addLayer({id: "campus-walkways", type: "line", source: "campus-roads",
    filter: ["==", ["get", "class"], "path"], paint: {"line-color": "#e7dac3", "line-width": ["interpolate", ["linear"], ["zoom"], 14, 0.6, 18, 3], "line-opacity": 0.88}});
}

function treePolygon(lon, lat, radius, seed) {
  const points = [];
  for (let side = 0; side < 7; side++) {
    const angle = side * Math.PI / 3.5 + seed * 0.41;
    const irregularity = 0.82 + 0.24 * (1 + Math.sin(seed * 13 + side * 7));
    const distance = radius * irregularity;
    points.push([lon + Math.cos(angle) * distance / (111320 * Math.cos(lat * Math.PI / 180)),
      lat + Math.sin(angle) * distance / 111320]);
  }
  points.push(points[0]);
  return points;
}

function addTrees(state) {
  const map = state.map;
  if (map.getSource("campus-trees")) return;
  const features = [];
  state.mapData.trees.forEach(([sourceLon, sourceLat], index) => {
    const offsetX = (Math.sin(index * 18.71) + Math.sin(index * 5.37)) * 3.2;
    const offsetY = (Math.cos(index * 12.43) + Math.sin(index * 8.91)) * 3.2;
    const lon = sourceLon + offsetX / (111320 * Math.cos(sourceLat * Math.PI / 180));
    const lat = sourceLat + offsetY / 111320;
    const scale = 1.55 + (0.5 + 0.5 * Math.sin(index * 7.63)) * 0.95;
    const deciduous = index % 5 !== 0;
    const canopy = ["#d7b95f", "#c9a459", "#e2c779", "#9fae73", "#b8bd79"][index % 5];
    for (const [tier, radius, base, height, color] of [
      ["trunk", 0.6 * scale, 0, 3.2 * scale, "#806b53"],
      ["lower", (deciduous ? 2.9 : 2.1) * scale, 2.2 * scale, 5.5 * scale,
        deciduous ? canopy : "#4f7058"],
      ["upper", (deciduous ? 2.1 : 1.4) * scale, 5.1 * scale, 7.5 * scale,
        deciduous ? canopy : "#385c49"],
    ]) {
      features.push({type: "Feature", geometry: {type: "Polygon", coordinates: [treePolygon(lon, lat, radius, index)]},
        properties: {tier, base, height, color}});
    }
  });
  map.addSource("campus-trees", {type: "geojson", data: {type: "FeatureCollection", features}});
  for (const tier of ["trunk", "lower", "upper"]) {
    map.addLayer({id: `campus-trees-${tier}`, type: "fill-extrusion", source: "campus-trees", minzoom: 16,
      filter: ["==", ["get", "tier"], tier], paint: {"fill-extrusion-color": ["get", "color"],
        "fill-extrusion-base": ["get", "base"], "fill-extrusion-height": ["get", "height"],
        "fill-extrusion-opacity": 0.91, "fill-extrusion-vertical-gradient": true}});
  }
}

function addBuildings(state) {
  if (state.map.getSource("campus-buildings")) return;
  state.map.addSource("campus-buildings", {type: "geojson", data: state.buildingData});
  state.map.addLayer({id: "campus-buildings-flat", type: "fill", source: "campus-buildings",
    filter: ["==", ["get", "campus"], false], paint: {"fill-color": ["get", "color"],
      "fill-outline-color": "#a9b2a4", "fill-opacity": 0.85}});
  state.map.addLayer({id: "campus-building-footprints", type: "fill", source: "campus-buildings",
    filter: ["==", ["get", "campus"], true], paint: {"fill-color": "#b6bba8",
      "fill-outline-color": "#9fa58f", "fill-opacity": 0.82}});
  state.map.addLayer({
    id: "campus-buildings-3d",
    type: "fill-extrusion",
    source: "campus-buildings",
    filter: ["==", ["get", "campus"], true],
    paint: {
      "fill-extrusion-color": ["get", "color"],
      "fill-extrusion-height": ["get", "height"],
      "fill-extrusion-base": 0,
      "fill-extrusion-opacity": 0.91,
      "fill-extrusion-vertical-gradient": true,
    },
  });
  state.map.addLayer({
    id: "campus-building-roofs",
    type: "fill-extrusion",
    source: "campus-buildings",
    filter: ["==", ["get", "campus"], true],
    paint: {
      "fill-extrusion-color": ["get", "roof_color"],
      "fill-extrusion-base": ["get", "height"],
      "fill-extrusion-height": ["+", ["get", "height"], 0.65],
      "fill-extrusion-opacity": 0.96,
    },
  });
}

function addArchitecture(state) {
  const map = state.map;
  if (map.getSource("campus-architecture")) return;
  const features = [];
  for (const building of state.buildingData.features) {
    const {campus, height} = building.properties;
    if (!campus || height < 4) continue;
    const ring = building.geometry.coordinates[0];
    const latitude = ring[0][1];
    const lonMeters = 111320 * Math.cos(latitude * Math.PI / 180);
    const latMeters = 111320;
    const area = ring.slice(0, -1).reduce((total, point, index) => {
      const next = ring[index + 1];
      return total + point[0] * next[1] - next[0] * point[1];
    }, 0);
    const outward = area > 0 ? -1 : 1;
    const edges = ring.slice(0, -1).map((start, index) => {
      const end = ring[index + 1];
      const dx = (end[0] - start[0]) * lonMeters;
      const dy = (end[1] - start[1]) * latMeters;
      return {start, end, dx, dy, length: Math.hypot(dx, dy)};
    }).filter(edge => edge.length >= 5).sort((a, b) => b.length - a.length).slice(0, 4);
    const floors = Math.max(1, Math.min(8, Math.floor((height - 1.2) / 3.2)));
    for (const edge of edges) {
      const count = Math.max(2, Math.min(10, Math.floor(edge.length / 3.6)));
      const normalX = outward * -edge.dy / edge.length;
      const normalY = outward * edge.dx / edge.length;
      for (let windowIndex = 0; windowIndex < count; windowIndex++) {
        const along = (windowIndex + 0.5) / count;
        const halfWidth = Math.min(0.36 / count, 1.5 / edge.length);
        const corners = [
          [along - halfWidth, 0.55], [along + halfWidth, 0.55],
          [along + halfWidth, 1.05], [along - halfWidth, 1.05],
        ].map(([fraction, offset]) => [
          edge.start[0] + (edge.end[0] - edge.start[0]) * fraction + normalX * offset / lonMeters,
          edge.start[1] + (edge.end[1] - edge.start[1]) * fraction + normalY * offset / latMeters,
        ]);
        corners.push(corners[0]);
        for (let floor = 0; floor < floors; floor++) {
          const base = floor * 3.2 + 1.4;
          features.push({type: "Feature", geometry: {type: "Polygon", coordinates: [corners]},
            properties: {base, top: Math.min(base + 1.45, height - 0.35),
              color: building.properties.name === "總圖書館" ? "#335d68" : "#4c706d"}});
        }
      }
    }
  }
  map.addSource("campus-architecture", {type: "geojson", data: {type: "FeatureCollection", features}});
  map.addLayer({id: "campus-windows", type: "fill-extrusion", source: "campus-architecture", minzoom: 15,
    paint: {"fill-extrusion-color": ["get", "color"], "fill-extrusion-base": ["get", "base"],
      "fill-extrusion-height": ["get", "top"], "fill-extrusion-opacity": 0.92}});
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
    element.textContent = landmark.name;
    element.setAttribute("aria-label", `查看${landmark.name}介紹`);
    element.addEventListener("click", event => {
      event.stopPropagation();
      const content = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = landmark.name;
      const description = document.createElement("p");
      description.textContent = landmark.description;
      const source = document.createElement("a");
      source.href = landmark.source;
      source.target = "_blank";
      source.rel = "noopener noreferrer";
      source.textContent = "清華官方圖片與介紹 ↗";
      content.append(title);
      if (landmark.photo) {
        const photo = document.createElement("img");
        photo.src = landmark.photo;
        photo.alt = `${landmark.name}照片`;
        photo.loading = "lazy";
        photo.className = "landmark-photo";
        const credit = document.createElement("a");
        credit.href = landmark.photoPage;
        credit.target = "_blank";
        credit.rel = "noopener noreferrer";
        credit.className = "landmark-credit";
        credit.textContent = `照片：${landmark.author}`;
        const license = document.createElement("a");
        license.href = "https://creativecommons.org/licenses/by-sa/4.0/";
        license.target = "_blank";
        license.rel = "noopener noreferrer";
        license.className = "landmark-credit";
        license.textContent = "CC BY-SA 4.0";
        content.append(photo, credit, document.createTextNode(" · "), license);
      }
      content.append(description, source);
      new state.lib.Popup({offset: 18}).setLngLat([lon, lat]).setDOMContent(content).addTo(state.map);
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
    !LANDMARKS.some(landmark => landmark.name === place.name)
  ).map((place) => {
    const element = document.createElement("div");
    element.className = `building-label${place.priority > 0 ? " is-key" : ""}`;
    element.textContent = place.display_name;
    element.setAttribute("aria-label", place.name);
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
    const labelWidth = Math.max(34, place.display_name.length * (place.priority > 0 ? 12 : 11) + 10);
    const rect = {left: point.x - labelWidth / 2 - 5, right: point.x + labelWidth / 2 + 5,
      top: point.y - 11, bottom: point.y + 11};
    if (accepted.some(other => rect.left < other.right && rect.right > other.left && rect.top < other.bottom && rect.bottom > other.top)) continue;
    accepted.push(rect);
    element.hidden = false;
    if (accepted.length >= maxCount) break;
  }
}

function updatePeople(state) {
  const signature = JSON.stringify(state.data.people);
  if (signature === state.peopleSignature) return;
  for (const marker of state.peopleMarkers) marker.remove();
  state.peopleSignature = signature;
  state.peopleMarkers = state.data.people.map((person) => {
    const element = document.createElement("button");
    element.type = "button";
    element.className = `person-marker${person.is_me ? " is-me" : ""}`;
    element.textContent = person.is_me ? "我" : (person.name[0] || "友");
    element.title = `${person.name} · ${person.activity || "在線"}`;
    element.setAttribute("aria-label", element.title);
    if (!person.is_me) element.addEventListener("click", (event) => {
      event.stopPropagation();
      state.setTriggerValue("friend", person.id);
    });
    return new state.lib.Marker({element, anchor: "center"})
      .setLngLat([person.lon, person.lat]).addTo(state.map);
  });
}

function attachBuildingPopup(state) {
  state.map.on("click", "campus-buildings-3d", (event) => {
    const feature = event.features && event.features[0];
    if (!feature) return;
    const props = feature.properties;
    const content = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = props.name;
    const occupants = document.createElement("div");
    occupants.textContent = `在這裡：${props.occupants}`;
    content.append(name, occupants);
    new state.lib.Popup({offset: 12}).setLngLat(event.lngLat).setDOMContent(content).addTo(state.map);
  });
  state.map.on("mouseenter", "campus-buildings-3d", () => {state.map.getCanvas().style.cursor = "pointer";});
  state.map.on("mouseleave", "campus-buildings-3d", () => {state.map.getCanvas().style.cursor = "";});
}

export default function({data, parentElement, setTriggerValue}) {
  let state = parentElement.__campusMapState;
  if (state) {
    const previousCenter = state.data.center;
    state.data = data;
    state.setTriggerValue = setTriggerValue;
    if (state.map) {
      if (state.styleChoice !== data.style) {
        state.styleChoice = data.style;
        state.onlineStyleFailed = false;
        state.map.setStyle(styleFor(data.style));
      }
      updateBuildingOccupancy(state);
      updateLabels(state);
      updatePeople(state);
      if (data.follow && (previousCenter.lat !== data.center.lat || previousCenter.lon !== data.center.lon)) {
        state.map.easeTo({center: [data.center.lon, data.center.lat], duration: 450});
      }
      state.map.resize();
    }
    return;
  }
  state = {data, setTriggerValue, map: null, lib: null, mapData: null,
    labelMarkers: [], peopleMarkers: [], styleChoice: data.style, onlineStyleFailed: false};
  parentElement.__campusMapState = state;
  Promise.resolve([MAPLIBRE, CAMPUS_MAP_DATA]).then(([lib, mapData]) => {
    if (!parentElement.isConnected) return;
    state.lib = lib;
    lib.setWorkerUrl(URL.createObjectURL(new Blob([MAPLIBRE_WORKER_SOURCE], {type: "text/javascript"})));
    state.mapData = mapData;
    updateBuildingOccupancy(state);
    const map = new lib.Map({
      container: parentElement.querySelector(".campus-map"),
      style: styleFor(state.data.style),
      center: [state.data.center.lon, state.data.center.lat],
      zoom: 16.5,
      pitch: window.matchMedia("(max-width: 719px)").matches ? 30 : 40,
      bearing: -18,
      minZoom: 14.5,
      maxZoom: 19,
      maxBounds: [[120.981, 24.779], [121.005, 24.805]],
      attributionControl: false,
    });
    state.map = map;
    map.addControl(new lib.NavigationControl({showCompass: true}), "top-right");
    map.on("style.load", () => {
      addScenery(state);
      addBuildings(state);
      addArchitecture(state);
      addTrees(state);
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
      map.resize();
    });
    state.resizeObserver = new ResizeObserver(() => map.resize());
    state.resizeObserver.observe(parentElement);
    map.on("moveend", () => layoutLabels(state));
    map.on("zoomend", () => layoutLabels(state));
    map.on("error", (event) => {
      if (event.error && !state.map.getSource("campus-buildings") && STYLES[state.styleChoice] && !state.onlineStyleFailed) {
        state.onlineStyleFailed = true;
        state.map.setStyle(LOCAL_STYLE);
      }
    });
  }).catch((error) => {
    console.error("Campus map initialization failed", error);
    parentElement.querySelector(".campus-map-error").textContent = `校園地圖載入失敗：${error.message || "未知錯誤"}`;
  });
}
