const STYLES = {
  "街道細節": "https://tiles.openfreemap.org/styles/liberty",
  "夜間": "https://tiles.openfreemap.org/styles/dark",
};

function tr(state, source, ...args) {
  const text = state.data.messages?.[source] ?? source ?? "";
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
const GROUND_COLORS = {
  campus: "#eceee0", open: "#e2e9d3", wood: "#b3cdb2", grass: "#d2e2c2", water: "#b5d8d4",
};
const SPORTS_COLORS = {infield: "#c6d3a6", pitch: "#a9c597", track: "#d3a796", lanes: "#fbf4e6"};
const CAMPUS_TERRAIN_EXAGGERATION = 1.2;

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

// Wall, roof and (where known) schematic height in metres.
const MATERIALS = {
  "總圖書館": ["#f2ede2", "#a9babd", 16],
  "工程一館": ["#dcb6a3", "#d9cdbf", 34],
  "台達館": ["#e2ddd2", "#93a7a8", 34],
  "新齋": ["#d8b2a0", "#bdb6a8"],
  "靜齋": ["#ece5d5", "#b8b6aa"],
  "名人堂": ["#e0cbb5", "#a99282"],
};
// 其他建築：米白牆面，屋頂從幾個低彩度的顏色中依位置挑一個，避免整片一樣灰。
const WALL = "#f3efe5";
const ROOFS = ["#b7c6c6", "#d2ac99", "#bccbb9", "#cbc3b4", "#adbec4"];
function roofFor(props) {
  const [west = 0, south = 0] = props.bbox || [];
  return ROOFS[Math.abs(Math.round((west * 7 + south * 13) * 1e4)) % ROOFS.length];
}

const CONSTRUCTION_NAME = "大禮堂";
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
  const site = mapData.buildings.features.find(feature => feature.properties.name === CONSTRUCTION_NAME);
  const place = mapData.labels.find(item => item.name === CONSTRUCTION_NAME);
  if (!site || !place) return;
  const ring = site.geometry.coordinates[0];
  const lonMeters = 111320 * Math.cos(place.lat * Math.PI / 180);
  const point = (x, y) => [place.lon + x / lonMeters, place.lat + y / 111320];
  const part = (outline, base, top, color) => ({
    type: "Feature",
    geometry: {type: "Polygon", coordinates: [[...outline, outline[0]]]},
    properties: {base, top, color},
  });
  const box = (x, y, width, depth, base, top, color) =>
    part([point(x, y), point(x + width, y), point(x + width, y + depth), point(x, y + depth)], base, top, color);
  const fence = ring.slice(0, -1).map(([lon, lat], index) => {
    const [nextLon, nextLat] = ring[index + 1];
    const dx = (nextLon - lon) * lonMeters;
    const dy = (nextLat - lat) * 111320;
    const length = Math.hypot(dx, dy);
    const offsetLon = -dy / length * 0.3 / lonMeters;
    const offsetLat = dx / length * 0.3 / 111320;
    return part([[lon + offsetLon, lat + offsetLat], [nextLon + offsetLon, nextLat + offsetLat],
      [nextLon - offsetLon, nextLat - offsetLat], [lon - offsetLon, lat - offsetLat]], 0, 2.5, "#655a70");
  });
  map.addSource("campus-construction", {type: "geojson", data: {
    type: "FeatureCollection",
    features: [
      part(ring.slice(0, -1), 0, 0.2, "#c5a37d"),
      ...fence,
      box(-6, 5, 10, 7, 0.2, 0.65, "#8e725e"),
      box(3, 9, 4, 4, 0.2, 1, "#887d74"),
      box(4, 10, 2, 2, 1, 17, "#e5a630"),
      box(-9, 10, 21, 2, 16, 18, "#e5a630"),
      box(10, 9.5, 3, 3, 14.5, 17, "#655a70"),
    ],
  }});
  map.addLayer({id: "campus-construction", type: "fill-extrusion", source: "campus-construction",
    paint: {"fill-extrusion-color": ["get", "color"], "fill-extrusion-base": ["get", "base"],
      "fill-extrusion-height": ["get", "top"]}});
  if (!state.constructionMarker) {
    state.constructionMarker = new state.lib.Marker({element: constructionSign(state), anchor: "bottom"})
      .setLngLat([place.lon, place.lat]).addTo(map);
  }
}

function updateBuildingOccupancy(state) {
  const signature = JSON.stringify(state.data.people);
  if (signature === state.occupancySignature && state.buildingData) return;
  const features = state.mapData.buildings.features.flatMap(feature => {
    const props = feature.properties;
    if (props.name === CONSTRUCTION_NAME || (props.campus && props.name === "校園建築")) return [];
    const [wall, roof, modelHeight] = MATERIALS[props.name] || (props.campus ? [WALL, roofFor(props)] : [props.color, "#d9d6c9"]);
    const height = props.campus ? modelHeight ?? Math.max(10.8, Math.min(36, props.height * 1.45)) : 0;
    const properties = {...props, color: wall, roof_color: roof, height};
    const ring = feature.geometry.coordinates[0];
    // Footprint junctions between the curved reading wing, atrium and stacks.
    if (props.name === "總圖書館" && ring.length === 25 &&
        ring[0][0] === 120.9945693 && ring[16][0] === 120.9944338) {
      const section = (outline, height, color, roof_color) => ({
        ...feature, geometry: {type: "Polygon", coordinates: [[...outline, outline[0]]]},
        properties: {...properties, height, color, roof_color},
      });
      return [
        section(ring.slice(3, 18), 16, wall, roof),
        section([ring[2], ring[3], ...ring.slice(17, 20)], 12, "#a9c3c4", "#c5d6d5"),
        section([...ring.slice(0, 3), ...ring.slice(19, -1)], 28, wall, roof),
      ];
    }
    return [{...feature, properties}];
  });
  for (const person of state.data.people) {
    for (const feature of features) {
      const [west, south, east, north] = feature.properties.bbox;
      if (person.lon < west || person.lon > east || person.lat < south || person.lat > north) continue;
      if (!pointInPolygon(person.lon, person.lat, feature.geometry.coordinates[0])) continue;
      const props = feature.properties;
      props.occupants = props.occupants === "無人" ? person.name : `${props.occupants}、${person.name}`;
      if (props.campus) props.color = "#efd3b4";
      break;
    }
  }
  state.buildingData = {type: "FeatureCollection", features};
  state.occupancySignature = signature;
  if (state.map && state.map.getSource("campus-buildings")) {
    state.map.getSource("campus-buildings").setData(state.buildingData);
  }
}

// OpenStreetMap relation 3927538: the outer shore and two island holes.
const SUCCESS_LAKE = {
  type: "Feature", properties: {kind: "water"},
  geometry: {type: "Polygon", coordinates: [
    [[120.9951183,24.7925484],[120.9950252,24.7924954],[120.9949089,24.7924819],[120.9948141,24.7925009],[120.9947425,24.7925324],[120.9947098,24.7925359],[120.9947416,24.7925993],[120.9947326,24.792646],[120.9946315,24.7927072],[120.9945805,24.7927728],[120.9945474,24.7928463],[120.9945433,24.7929435],[120.9944953,24.7929828],[120.9945782,24.7930641],[120.9948394,24.7932509],[120.9948812,24.7933386],[120.9948514,24.793471],[120.9948022,24.7935008],[120.994754,24.7935153],[120.9946941,24.7935403],[120.9946151,24.7935868],[120.9945551,24.7936224],[120.9945092,24.7937054],[120.9945641,24.7938641],[120.9946206,24.7939804],[120.994692,24.7940741],[120.9947726,24.7941577],[120.9948656,24.7941999],[120.9949303,24.7942122],[120.99508,24.7942408],[120.9954682,24.7942508],[120.9957295,24.7941906],[120.995872,24.7941311],[120.996058,24.7940348],[120.9964144,24.7938512],[120.9965849,24.7937623],[120.9966483,24.7937245],[120.9967036,24.7936663],[120.9967325,24.7934887],[120.9966766,24.7933247],[120.9965351,24.7931634],[120.9963684,24.7930339],[120.9962288,24.7929861],[120.9961055,24.793023],[120.9959832,24.7930776],[120.9958523,24.7931218],[120.9951183,24.7925484]],
    [[120.9951202,24.793638],[120.9951788,24.7935628],[120.9950807,24.7934996],[120.995022,24.7935748],[120.9951202,24.793638]],
    [[120.9964486,24.7936584],[120.9964898,24.7936753],[120.9965274,24.7936763],[120.9965598,24.7936772],[120.9966064,24.7936549],[120.9966284,24.7936225],[120.9966372,24.7935891],[120.9966323,24.793537],[120.9966035,24.7934968],[120.9965724,24.7934742],[120.9965382,24.7934579],[120.9964889,24.7934531],[120.9964652,24.793462],[120.9964492,24.7934679],[120.9964207,24.7934886],[120.9964015,24.7935167],[120.9963973,24.7935505],[120.996403,24.7935882],[120.9964257,24.7936288],[120.9964486,24.7936584]]
  ]},
};

function addScenery(state) {
  const map = state.map;
  if (map.getSource("campus-ground")) return;
  const boundary = {type: "FeatureCollection", features: state.mapData.boundary.map(ring => ({
    type: "Feature", geometry: {type: "Polygon", coordinates: [ring]}, properties: {},
  }))};
  map.addSource("campus-boundary", {type: "geojson", data: boundary});
  map.addLayer({id: "campus-floor", type: "fill", source: "campus-boundary",
    paint: {"fill-color": GROUND_COLORS.campus, "fill-opacity": 0.95}});
  map.addSource("campus-ground", {type: "geojson", data: {type: "FeatureCollection", features: [...state.mapData.ground.features, SUCCESS_LAKE]}, attribution: '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>'});
  map.addLayer({id: "campus-landscape", type: "fill", source: "campus-ground",
    filter: ["!=", ["get", "kind"], "water"],
    paint: {"fill-color": ["match", ["get", "kind"], "wood", GROUND_COLORS.wood,
      "grass", GROUND_COLORS.grass, GROUND_COLORS.open], "fill-opacity": 0.86}});
  map.addLayer({id: "campus-water", type: "fill", source: "campus-ground",
    filter: ["==", ["get", "kind"], "water"],
    paint: {"fill-color": GROUND_COLORS.water}});
  map.addLayer({id: "campus-shoreline", type: "line", source: "campus-ground",
    filter: ["==", ["get", "kind"], "water"],
    paint: {"line-color": "#e8e1cf", "line-width": ["interpolate", ["linear"], ["zoom"], 15, 1, 18, 3]}});
  map.addSource("campus-roads", {type: "geojson", data: state.mapData.roads});
  map.addLayer({id: "campus-street-casing", type: "line", source: "campus-roads",
    filter: ["==", ["get", "class"], "street"], paint: {"line-color": "#d6d4c6", "line-width": ["interpolate", ["linear"], ["zoom"], 14, 2, 18, 10]}});
  map.addLayer({id: "campus-streets", type: "line", source: "campus-roads",
    filter: ["==", ["get", "class"], "street"], paint: {"line-color": "#f8f6ef", "line-width": ["interpolate", ["linear"], ["zoom"], 14, 1, 18, 8]}});
  map.addLayer({id: "campus-walkways", type: "line", source: "campus-roads",
    filter: ["==", ["get", "class"], "path"], paint: {"line-color": "#efe7d6", "line-width": ["interpolate", ["linear"], ["zoom"], 14, 0.6, 18, 3], "line-opacity": 0.9}});
  map.addSource("campus-sports-ground", {type: "geojson", data: CAMPUS_SPORTS_GROUND});
  for (const kind of ["infield", "pitch", "track"]) {
    map.addLayer({id: `campus-sports-${kind}`, type: "fill", source: "campus-sports-ground",
      filter: ["==", ["get", "kind"], kind],
      paint: {"fill-color": SPORTS_COLORS[kind],
        "fill-outline-color": kind === "pitch" ? "#e8efda" : SPORTS_COLORS[kind]}});
  }
  map.addLayer({id: "campus-sports-lanes", type: "line", source: "campus-sports-ground", minzoom: 15.5,
    filter: ["==", ["get", "kind"], "lanes"],
    paint: {"line-color": SPORTS_COLORS.lanes, "line-opacity": 0.82,
      "line-width": ["interpolate", ["linear"], ["zoom"], 15.5, 0.55, 18, 1.25]}});
}

function addSurroundings(state) {
  const {map, surroundings} = state;
  if (!surroundings || !map?.getLayer("campus-floor") || map.getSource("campus-surroundings") ||
      (STYLES[state.styleChoice] && !state.onlineStyleFailed)) return;
  map.addSource("campus-surroundings", {type: "geojson", data: surroundings});
  map.addLayer({id: "surrounding-parks", type: "fill", source: "campus-surroundings",
    filter: ["in", ["get", "kind"], ["literal", ["water", "green"]]],
    paint: {"fill-color": ["match", ["get", "kind"], "water", "#bcd8d4", "#d3e0c6"]}}, "campus-floor");
  map.addLayer({id: "surrounding-road-casing", type: "line", source: "campus-surroundings",
    filter: ["in", ["get", "kind"], ["literal", ["main", "local"]]],
    layout: {"line-join": "round", "line-cap": "round"},
    paint: {"line-color": "#dcd6c8", "line-width": ["interpolate", ["linear"], ["zoom"], 13, 1.3, 17, 5]}}, "campus-floor");
  map.addLayer({id: "surrounding-streets", type: "line", source: "campus-surroundings",
    filter: ["in", ["get", "kind"], ["literal", ["main", "local", "path", "stream"]]],
    layout: {"line-join": "round", "line-cap": "round"},
    paint: {"line-color": ["match", ["get", "kind"], "main", "#f9f3e4", "stream", "#b3d1cd", "#fbfaf4"],
      "line-width": ["interpolate", ["linear"], ["zoom"], 13, 0.6, 17,
        ["match", ["get", "kind"], "main", 4.1, "local", 3.2, 1.5]]}}, "campus-floor");
}

function treePolygon(lon, lat, radius, seed) {
  const points = [];
  for (let side = 0; side < 8; side++) {
    const angle = side * Math.PI / 4 + seed * 0.41;
    // Opposite pairs keep all three tiers centered over the trunk on terrain.
    const irregularity = 0.88 + 0.17 * (1 + Math.sin(seed * 13 + (side % 4) * 7));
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
    const canopy = ["#a8c49c", "#93b690", "#bcd3a5", "#ecc8cb", "#9fc2a3", "#b2cba0", "#8fb08f"][index % 7];
    for (const [tier, radius, base, height, color] of [
      ["trunk", 0.76 * scale, 0, 3.45 * scale, "#a08b70"],
      ["lower", (deciduous ? 3.85 : 2.8) * scale, 2.2 * scale, 5.5 * scale,
        deciduous ? canopy : "#7a9e86"],
      ["upper", (deciduous ? 2.95 : 1.9) * scale, 5.1 * scale, 7.5 * scale,
        deciduous ? canopy : "#668c76"],
    ]) {
      features.push({type: "Feature", geometry: {type: "Polygon", coordinates: [treePolygon(lon, lat, radius, index)]},
        properties: {tier, base, height, color}});
    }
  });
  map.addSource("campus-trees", {type: "geojson", data: {type: "FeatureCollection", features}});
  for (const tier of ["trunk", "lower", "upper"]) {
    map.addLayer({id: `campus-trees-${tier}`, type: "fill-extrusion", source: "campus-trees", minzoom: 15.4,
      filter: ["==", ["get", "tier"], tier], paint: {"fill-extrusion-color": ["get", "color"],
        "fill-extrusion-base": ["get", "base"], "fill-extrusion-height": ["get", "height"],
        "fill-extrusion-opacity": 1, "fill-extrusion-vertical-gradient": true}});
  }
}

function addBuildings(state) {
  if (state.map.getSource("campus-buildings")) return;
  state.map.addSource("campus-buildings", {type: "geojson", data: state.buildingData});
  state.map.addLayer({id: "campus-buildings-flat", type: "fill", source: "campus-buildings",
    filter: ["==", ["get", "campus"], false], paint: {"fill-color": ["get", "color"],
      "fill-outline-color": "#c9cfc1", "fill-opacity": 0.85}});
  state.map.addLayer({id: "campus-building-footprints", type: "fill", source: "campus-buildings",
    filter: ["==", ["get", "campus"], true], paint: {"fill-color": "#d7d9cb",
      "fill-outline-color": "#c3c6b5", "fill-opacity": 0.82}});
  state.map.addLayer({
    id: "campus-buildings-3d",
    type: "fill-extrusion",
    source: "campus-buildings",
    filter: ["==", ["get", "campus"], true],
    paint: {
      "fill-extrusion-color": ["get", "color"],
      "fill-extrusion-height": ["get", "height"],
      "fill-extrusion-base": 0,
      "fill-extrusion-opacity": 1,
      "fill-extrusion-vertical-gradient": false,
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
      "fill-extrusion-height": ["+", ["get", "height"], 1.1],
      "fill-extrusion-opacity": 1,
    },
  });
}

function extrusionAnchor(ring) {
  // MapLibre anchors each extrusion at the average of its unique closing-ring vertices.
  const points = ring.slice(0, -1);
  const sum = points.reduce(([lon, lat], point) => [lon + point[0], lat + point[1]], [0, 0]);
  return sum.map(value => value / points.length);
}

function foundationSegments(edges, outward, lonMeters, wallAnchor) {
  const foundations = [];
  for (const edge of edges) {
    const count = Math.ceil(edge.length / 7);
    const nx = outward * -edge.dy / edge.length / lonMeters;
    const ny = outward * edge.dx / edge.length / 111320;
    const point = (t, inset) => [
      edge.start[0] + (edge.end[0] - edge.start[0]) * t + nx * inset,
      edge.start[1] + (edge.end[1] - edge.start[1]) * t + ny * inset,
    ];
    for (let i = 0; i < count; i++) {
      const a = i / count, b = (i + 1) / count;
      const ring = [point(a, -0.7), point(b, -0.7), point(b, 0.05), point(a, 0.05)];
      ring.push(ring[0]);
      foundations.push({wallAnchor, anchor: extrusionAnchor(ring),
        geometry: {type: "Polygon", coordinates: [ring]}});
    }
  }
  return foundations;
}

function addArchitecture(state) {
  const map = state.map;
  if (map.getSource("campus-architecture")) return;
  const columns = [];
  const foundations = [];
  // OSM way 257800405 follows the concrete bridge to the island pavilion.
  const [a, b] = [[120.9948653,24.7934226],[120.9950781,24.793557]];
  const dx = (b[0] - a[0]) * 101060;
  const dy = (b[1] - a[1]) * 111320;
  const length = Math.hypot(dx, dy);
  const nx = -dy / length * 1.4 / 101060;
  const ny = dx / length * 1.4 / 111320;
  const deck = [[a[0]+nx,a[1]+ny], [b[0]+nx,b[1]+ny], [b[0]-nx,b[1]-ny], [a[0]-nx,a[1]-ny]];
  const bridge = {type: "Feature", geometry: {type: "Polygon", coordinates: [[...deck, deck[0]]]},
    properties: {base: 0.7, top: 1.25, color: "#ddd2bf"}};
  // Keep windows on phones while limiting the amount of 3D geometry.
  const maxWindowsPerFloor = state.compact ? 4 : 10;
  const maxFloors = state.compact ? 3 : 9;
  const windowHalfWidthMeters = state.compact ? 2 : 1.5;
  for (const building of state.buildingData.features) {
    const {campus, height} = building.properties;
    if (!campus || height < 4) continue;
    const ring = building.geometry.coordinates[0];
    const wallAnchor = extrusionAnchor(ring);
    const color = building.properties.name === "總圖書館" ? "#8fb0b6" : "#a3b9b8";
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
    }).filter(edge => edge.length > 0);
    foundations.push(...foundationSegments(edges, outward, lonMeters, wallAnchor));
    const floors = Math.max(1, Math.min(9, Math.floor((height - 1.2) / 3.2)));
    const visibleFloors = Math.min(floors, maxFloors);
    for (const edge of edges.filter(edge => edge.length >= 5).sort((a, b) => b.length - a.length).slice(0, 4)) {
      const count = Math.max(2, Math.min(maxWindowsPerFloor, Math.floor(edge.length / 3.6)));
      const normalX = outward * -edge.dy / edge.length;
      const normalY = outward * edge.dx / edge.length;
      for (let windowIndex = 0; windowIndex < count; windowIndex++) {
        const along = (windowIndex + 0.5) / count;
        const halfWidth = Math.min(0.36 / count, windowHalfWidthMeters / edge.length);
        const corners = [
          [along - halfWidth, -0.18], [along + halfWidth, -0.18],
          [along + halfWidth, 0.32], [along - halfWidth, 0.32],
        ].map(([fraction, offset]) => [
          edge.start[0] + (edge.end[0] - edge.start[0]) * fraction + normalX * offset / lonMeters,
          edge.start[1] + (edge.end[1] - edge.start[1]) * fraction + normalY * offset / latMeters,
        ]);
        corners.push(corners[0]);
        const rows = [];
        for (let row = 0; row < visibleFloors; row++) {
          const floor = visibleFloors === 1 ? 0 : Math.round(row * (floors - 1) / (visibleFloors - 1));
          const base = floor * 3.2 + 1.4;
          rows.push({base, top: Math.min(base + 1.45, height - 0.35)});
        }
        columns.push({wallAnchor, windowAnchor: extrusionAnchor(corners),
          geometry: {type: "Polygon", coordinates: [corners]}, rows, color});
      }
    }
  }
  state.architecture = {bridge, columns, foundations};
  map.addSource("campus-architecture", {type: "geojson", data: {type: "FeatureCollection", features: [bridge]}});
  map.addLayer({id: "campus-foundations", type: "fill-extrusion", source: "campus-architecture",
    filter: ["==", ["get", "foundation"], true],
    paint: {"fill-extrusion-color": "#d4cdbd", "fill-extrusion-base": 0,
      "fill-extrusion-height": ["get", "top"]}}, "campus-buildings-3d");
  map.addLayer({id: "campus-windows", type: "fill-extrusion", source: "campus-architecture", minzoom: 15,
    filter: ["!", ["has", "foundation"]],
    paint: {"fill-extrusion-color": ["get", "color"], "fill-extrusion-base": ["get", "base"],
      "fill-extrusion-height": ["get", "top"], "fill-extrusion-opacity": 0.92}});
}

function alignArchitecture(state) {
  const source = state.map.getSource("campus-architecture");
  const architecture = state.architecture;
  if (!source || !architecture) return;

  // Each small window polygon gets its own terrain offset in MapLibre.
  // Compensate for the difference so its floors line up with the parent wall.
  const elevation = (point) => state.map.queryTerrainElevation(point) ?? 0;
  const wallElevations = new Map();
  const offsetAt = (wallAnchor, point) => {
    if (!wallElevations.has(wallAnchor)) wallElevations.set(wallAnchor, elevation(wallAnchor));
    return Math.round((wallElevations.get(wallAnchor) - elevation(point)) * 10) / 10;
  };
  const offsets = architecture.columns.map(({wallAnchor, windowAnchor}) => offsetAt(wallAnchor, windowAnchor));
  // MapLibre's walls extend 10 m below their anchor. Extend their footings on steeper sides.
  const footings = architecture.foundations.map(({wallAnchor, anchor}) => Math.max(0, offsetAt(wallAnchor, anchor) - 7));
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
    attribution: `${tr(state, "高程資料")}: <a href="https://registry.opendata.aws/terrain-tiles/">Mapzen Terrain Tiles</a>`,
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

function compileBusLeg(leg) {
  let distance = 0;
  const segments = [];
  for (let i = 1; i < leg.points.length; i++) {
    const [a, b] = [leg.points[i - 1], leg.points[i]];
    const east = (b[0] - a[0]) * 101060;
    const north = (b[1] - a[1]) * 111320;
    const length = Math.hypot(east, north);
    if (!length) continue;
    segments.push({a, b, length, start: distance, heading: Math.atan2(east, north) * 180 / Math.PI});
    distance += length;
  }
  return {...leg, segments, distance};
}

const BUS_ROUTES = Object.fromEntries(
  Object.entries(CAMPUS_BUS_ROUTES).map(([line, legs]) => [line, legs.map(compileBusLeg)]),
);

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
  const line = item.line ? tr(state, item.line) : "";
  if (item.type === "stop") return tr(state, "校巴站牌 · {0}{1}", tr(state, item.name), line ? tr(state, "（{0}）", line) : "");
  return item.type === "bike" ? `YouBike · ${tr(state, item.name)}` : tr(state, "校巴{0} · 估計位置", line);
}

function transportDetails(state, item) {
  const content = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = transportTitle(state, item);
  content.append(title);
  const details = item.type === "bike"
    ? item.can_rent == null
      ? [tr(state, "暫無即時站況")]
      : [tr(state, "{0} 輛可借 · {1} 格可還", item.can_rent, item.can_return),
        `${item.updated_at} · ${item.source}`]
    : item.type === "stop"
      ? [tr(state, "校園公車停靠站。發車資訊可到通勤頁查看。")]
      : [tr(state, "{0} 自{1}發車 · 下一站 {2}", item.departure, tr(state, item.origin), tr(state, item.next_stop)),
        tr(state, "依班表與道路距離推算，非 GPS 即時位置")];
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
    const label = tr(state, landmark.name);
    element.textContent = label;
    element.setAttribute("aria-label", tr(state, "查看{0}介紹", label));
    element.addEventListener("click", event => {
      event.stopPropagation();
      const content = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = label;
      const description = document.createElement("p");
      description.textContent = tr(state, landmark.description);
      const source = document.createElement("a");
      source.href = landmark.source;
      source.target = "_blank";
      source.rel = "noopener noreferrer";
      source.textContent = tr(state, "清華官方圖片與介紹 ↗");
      content.append(title);
      if (landmark.photo) {
        const photo = document.createElement("img");
        photo.src = landmark.photo;
        photo.alt = tr(state, "{0}照片", label);
        photo.loading = "lazy";
        photo.className = "landmark-photo";
        const credit = document.createElement("a");
        credit.href = landmark.photoPage;
        credit.target = "_blank";
        credit.rel = "noopener noreferrer";
        credit.className = "landmark-credit";
        credit.textContent = tr(state, "照片：{0}", landmark.author);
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
    place.name !== CONSTRUCTION_NAME && !LANDMARKS.some(landmark => landmark.name === place.name)
  ).map((place) => {
    const element = document.createElement("div");
    element.className = `building-label${place.priority > 0 ? " is-key" : ""}`;
    element.textContent = state.data.messages?.[place.name] || place.display_name;
    element.setAttribute("aria-label", tr(state, place.name));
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

function personMarker(state, person) {
  const element = document.createElement(person.is_me ? "div" : "button");
  if (!person.is_me) element.type = "button";
  const minutes = person.updated_at ? Math.floor((Date.now() - Date.parse(person.updated_at)) / 60000) : 0;
  const stale = !person.is_me && minutes >= 5;
  element.className = `person-marker${person.is_me ? " is-me" : ""}${stale ? " is-stale" : ""}`;
  element.title = `${person.name} · ${person.activity || tr(state, "在線")}` +
    (stale ? ` · ${tr(state, "{0} 分鐘前").replace("{0}", minutes)}` : "");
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
  element.append(avatar, name);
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
    const content = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = tr(state, props.name);
    const occupants = document.createElement("div");
    occupants.textContent = tr(state, "在這裡：{0}", props.occupants === "無人" ? tr(state, "無人") : props.occupants);
    content.append(name, occupants);
    new state.lib.Popup({offset: 12}).setLngLat(event.lngLat).setDOMContent(content).addTo(state.map);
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
  for (const ring of map.boundary) fill([ring], GROUND_COLORS.campus);
  for (const feature of [...map.ground.features, SUCCESS_LAKE]) {
    fill(feature.geometry.coordinates, GROUND_COLORS[feature.properties.kind] || GROUND_COLORS.open);
  }
  for (const road of map.roads.features) {
    context.beginPath();
    trace(road.geometry.coordinates);
    context.lineWidth = road.properties.class === "street" ? 2 : 1;
    context.strokeStyle = "#fffdf1";
    context.stroke();
  }
  for (const {geometry, properties: {kind}} of CAMPUS_SPORTS_GROUND.features) {
    if (geometry.type === "Polygon") {
      fill(geometry.coordinates, SPORTS_COLORS[kind]);
    } else {
      context.beginPath();
      for (const lane of geometry.coordinates) trace(lane);
      context.strokeStyle = SPORTS_COLORS[kind];
      context.lineWidth = 0.65;
      context.stroke();
    }
  }
  for (const building of state.buildingData.features) {
    fill(building.geometry.coordinates, building.properties.color);
  }
  const site = map.buildings.features.find(feature => feature.properties.name === CONSTRUCTION_NAME);
  if (site) fill(site.geometry.coordinates, "#c5a37d");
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
    const label = tr(state, place.name);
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
  const construction = map.labels.find(place => place.name === CONSTRUCTION_NAME);
  if (construction) {
    const [x, y] = project([construction.lon, construction.lat]);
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
    close.textContent = tr(state, "關閉");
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
  dot.setAttribute("aria-label", tr(state, "我的位置"));
  return dot;
}

function syncLocationDot(state) {
  if (!state.map || !state.localPosition) return;
  if (!state.locationMarker) {
    state.locationMarker = new state.lib.Marker({element: locationDot(state)}).setLngLat(state.localPosition).addTo(state.map);
    return;
  }
  state.locationMarker.setLngLat(state.localPosition);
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
  button.addEventListener("click", () => {
    state.manualMapView = true;
    if (state.data.online === false) {
      resetToCampus(state);
      return;
    }
    if (!navigator.geolocation || !window.isSecureContext) {
      showMessage(tr(state, "請用 HTTPS 開啟網站以使用定位"));
      resetToCampus(state);
      return;
    }
    button.disabled = true;
    showMessage(tr(state, "正在取得位置…"), false);
    navigator.geolocation.getCurrentPosition(({coords}) => {
      button.disabled = false;
      if (state.data.online === false) {
        status.hidden = true;
        resetToCampus(state);
        return;
      }
      const {longitude: lon, latitude: lat} = coords;
      const [[west, south], [east, north]] = MAP_BOUNDS;
      if (lon < west || lon > east || lat < south || lat > north) {
        showMessage(tr(state, "你目前在地圖範圍外"));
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
      showMessage(tr(state, error.code === 1 ? "請允許瀏覽器使用位置" : "目前無法取得位置，請再試一次"));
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
    const wasOnline = state.data.online;
    state.data = data;
    state.setTriggerValue = setTriggerValue;
    refreshBusAnimation(state);
    const modeChanged = previousMode !== data.center_mode;
    if ((modeChanged && data.center_mode === "campus") || (wasOnline !== false && data.online === false)) {
      resetToCampus(state);
    } else if (modeChanged && data.center_mode === "device" && !state.manualMapView) {
      state.previewCenter = [data.center.lon, data.center.lat];
      state.map?.easeTo({center: state.previewCenter, duration: 400});
    }
    updateBuildingOccupancy(state);
    drawCampusPreview(state);
    if (state.map) {
      if (state.styleChoice !== data.style) {
        state.styleChoice = data.style;
        state.onlineStyleFailed = false;
        state.map.setStyle(styleFor(data.style));
      }
      updateLabels(state);
      updatePeople(state);
      updateTransport(state);
    }
    return state.dispose;
  }
  state = {data, setTriggerValue, map: null, lib: null, host, preview, mapData: CAMPUS_MAP_DATA,
    compact: window.matchMedia("(max-width: 719px)").matches,
    previewCenter: [data.center.lon, data.center.lat], previewZoom: 1,
    labelMarkers: [], peopleMarkers: [], transportMarkers: new Map(), movingBuses: [], styleChoice: data.style, onlineStyleFailed: false};
  parentElement.__campusMapState = state;
  status.textContent = tr(state, "2D 校園地圖 · 3D 載入中");
  preview.querySelector("canvas").setAttribute("aria-label", tr(state, "清華大學校園平面地圖"));
  const locate = host.querySelector(".campus-locate");
  locate.title = tr(state, "定位我的位置");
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
        "NavigationControl.ZoomIn": tr(state, "放大"),
        "NavigationControl.ZoomOut": tr(state, "縮小"),
        "NavigationControl.ResetBearing": tr(state, "將地圖轉回正北"),
        "AttributionControl.ToggleAttribution": tr(state, "切換地圖資料來源"),
        "AttributionControl.MapFeedback": tr(state, "地圖意見回饋"),
        "Popup.Close": tr(state, "關閉"),
      },
      attributionControl: {compact: compactAttribution},
    });
    state.map = map;
    // 地圖資料來源只留一個 ⓘ 按鈕，預設收起，點了才展開。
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
      addArchitecture(state);
      addTrees(state);
      addConstructionSite(state);
      addTransportModels(state);
      addCampusSignal(map);
      addCampusTerrain(state);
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
