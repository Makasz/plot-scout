// The valuation in valuation.py, for the browser. tests/test_publish.py requires both to agree.

const MAX_DISTANCE_M = 8000;
const MAX_AGE_DAYS = 3 * 365;
const MAX_AREA_RATIO = 3;
const NEIGHBOURS = 12;
const MIN_COMPARABLES = 5;
const DAY_MS = 86_400_000;

export const readSales = ({ columns, rows }) =>
  rows.map((row) => Object.fromEntries(columns.map((name, i) => [name, row[i]])));

/** Price range for the whole plot, or null if there is too little evidence. */
export function estimate(plot, sales, asOf) {
  const nearby = [];
  for (const sale of sales) {
    const age = (Date.parse(asOf) - Date.parse(sale.sold_on)) / DAY_MS;
    const ratio = Math.abs(Math.log(sale.area_m2 / plot.area_m2));
    const distance = Math.hypot(sale.x - plot.x, sale.y - plot.y);
    if (
      sale.zone === plot.zone && age > 0 && age <= MAX_AGE_DAYS &&
      ratio <= Math.log(MAX_AREA_RATIO) && distance <= MAX_DISTANCE_M
    ) {
      const weight = Math.exp(-distance / 1500 - age / 700 - ratio / 0.6);
      nearby.push({ sale, distance, weight, price_m2: sale.price_pln / sale.area_m2 });
    }
  }
  if (nearby.length < MIN_COMPARABLES) return null;
  const comparables = nearby.sort((a, b) => b.weight - a.weight).slice(0, NEIGHBOURS);
  const at = (q) => quantile(comparables, q) * plot.area_m2;
  return { low: at(0.05), middle: at(0.5), high: at(0.95), comparables };
}

function quantile(comparables, q) {
  const ordered = [...comparables].sort((a, b) => a.price_m2 - b.price_m2);
  const target = q * ordered.reduce((sum, c) => sum + c.weight, 0);
  let running = 0;
  for (const c of ordered) {
    running += c.weight;
    if (running >= target) return c.price_m2;
  }
  return ordered.at(-1).price_m2;
}

/** Read the answer of the national cadastre (ULDK), as parcels.py does. */
export function readParcel(answer) {
  const [status, body = ""] = answer.split("\n");
  if (status.trim() !== "0") return null;
  const [id, commune, region, shape] = body.split("|");
  const rings = [...shape.matchAll(/\(([^()]+)\)/g)].map(([, ring]) =>
    ring.split(",").map((pair) => pair.trim().split(/\s+/).map(Number)));
  const [xs, ys] = [0, 1].map((axis) => rings[0].map((point) => point[axis]));
  const [outer, ...holes] = rings.map(ringArea);
  return {
    id,
    place: `${region}, ${commune}`,
    x: (Math.min(...xs) + Math.max(...xs)) / 2,
    y: (Math.min(...ys) + Math.max(...ys)) / 2,
    area_m2: holes.reduce((area, hole) => area - hole, outer),
  };
}

function ringArea(ring) {
  const twice = ring.reduce((sum, [a, b], i) => {
    const [c, d] = ring[(i + 1) % ring.length];
    return sum + a * d - b * c;
  }, 0);
  return Math.abs(twice) / 2;
}

// Poland's national grid, EPSG:2180: a transverse Mercator projection on the GRS80 ellipsoid.
const A = 6378137;
const E2 = 0.00669438002290;
const K0 = 0.9993;
const LON0 = (19 * Math.PI) / 180;
const EP2 = E2 / (1 - E2);

const meridian = (lat) =>
  A * ((1 - E2 / 4 - (3 * E2 ** 2) / 64 - (5 * E2 ** 3) / 256) * lat -
    ((3 * E2) / 8 + (3 * E2 ** 2) / 32 + (45 * E2 ** 3) / 1024) * Math.sin(2 * lat) +
    ((15 * E2 ** 2) / 256 + (45 * E2 ** 3) / 1024) * Math.sin(4 * lat) -
    ((35 * E2 ** 3) / 3072) * Math.sin(6 * lat));

export function toGrid(latDegrees, lonDegrees) {
  const lat = (latDegrees * Math.PI) / 180;
  const n = A / Math.sqrt(1 - E2 * Math.sin(lat) ** 2);
  const t = Math.tan(lat) ** 2;
  const c = EP2 * Math.cos(lat) ** 2;
  const a = ((lonDegrees * Math.PI) / 180 - LON0) * Math.cos(lat);
  const x = K0 * n * (a + ((1 - t + c) * a ** 3) / 6 +
    ((5 - 18 * t + t ** 2 + 72 * c - 58 * EP2) * a ** 5) / 120) + 500_000;
  const y = K0 * (meridian(lat) + n * Math.tan(lat) * (a ** 2 / 2 +
    ((5 - t + 9 * c + 4 * c ** 2) * a ** 4) / 24 +
    ((61 - 58 * t + t ** 2 + 600 * c - 330 * EP2) * a ** 6) / 720)) - 5_300_000;
  return { x, y };
}

/** The inverse, found by correcting a guess until it lands on the point. */
export function toDegrees(x, y) {
  let [lat, lon] = [52, 19];
  for (let i = 0; i < 20; i++) {
    const guess = toGrid(lat, lon);
    lat += (y - guess.y) / 111_200;
    lon += (x - guess.x) / (111_300 * Math.cos((lat * Math.PI) / 180));
  }
  return [lat, lon];
}
