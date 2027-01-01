import { estimate, readParcel, readSales, toDegrees, toGrid } from "./value.js";

const STALE_DAYS = 180;
const LATE_DAYS = 14; // the data is refreshed weekly
const POZNAN = [52.41, 16.93];

const $ = (id) => document.getElementById(id);
const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "Europe/Warsaw" });
const daysSince = (day) => (Date.parse(today()) - Date.parse(day)) / 86_400_000;
const number = (value) => Math.round(value).toLocaleString("en-GB");
const thousands = (value) => number(Math.round(value / 1000) * 1000);

let sales = [];
let status;
let point; // where the plot is, EPSG:2180
let showPoint = () => {};
let lookup = 0; // only the newest parcel lookup or map click may set the point

function setPoint(x, y, description) {
  point = { x, y };
  $("place").textContent = description;
  $("result").hidden = true;
  showPoint(toDegrees(x, y));
}

function drawMap() {
  if (!window.L) return; // the parcel number still works without a map
  const map = L.map("map", { preferCanvas: true }).setView(POZNAN, 10);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map);
  const marker = L.circleMarker(POZNAN, { radius: 9, color: "#b3261e", weight: 3 });
  showPoint = (at) => {
    marker.setLatLng(at).addTo(map);
    map.setView(at, Math.max(map.getZoom(), 14));
  };
  map.on("click", ({ latlng }) => {
    lookup++;
    const { x, y } = toGrid(latlng.lat, latlng.lng);
    setPoint(x, y, "Using the point you clicked. Enter the area yourself.");
  });
}

async function findParcel() {
  const id = $("parcel").value.trim();
  if (!id) return;
  const mine = ++lookup;
  point = undefined;
  $("result").hidden = true;
  $("place").textContent = "Looking up the parcel…";
  const query = new URLSearchParams({
    request: "GetParcelById", id, result: "id,commune,region,geom_wkt", srid: "2180",
  });
  try {
    const response = await fetch(`https://uldk.gugik.gov.pl/?${query}`);
    if (!response.ok) throw new Error(response.status);
    const parcel = readParcel(await response.text());
    if (mine !== lookup) return;
    if (!parcel) {
      $("place").textContent = "The cadastre has no parcel with this number.";
      return;
    }
    $("area").value = Math.round(parcel.area_m2);
    setPoint(parcel.x, parcel.y, `${parcel.id}, ${parcel.place}`);
  } catch {
    if (mine !== lookup) return;
    $("place").textContent = "The cadastre didn't answer. Click the plot on the map instead.";
  }
}

function showValue() {
  if (!point) {
    $("place").textContent = "Find the parcel or click the plot on the map first.";
    return;
  }
  const plot = { ...point, area_m2: Number($("area").value), zone: $("zone").value };
  const value = estimate(plot, sales, today());
  $("result").hidden = false;
  $("sales").hidden = !value;
  $("stale").hidden = true;
  $("middle").textContent = $("reliability").textContent = "";
  if (!value) {
    $("range").textContent = "Not enough evidence";
    $("middle").textContent =
      "Fewer than five similar plots with this zoning were sold within 8 km in the last three years.";
    return;
  }
  $("range").textContent = `${thousands(value.low)} to ${thousands(value.high)} zł`;
  const asking = Number($("asking").value);
  const gap = Math.round((asking / value.middle - 1) * 100);
  $("middle").textContent = `Middle of the range: ${thousands(value.middle)} zł.` + (asking
    ? ` The asking price is ${gap === 0 ? "about the same" : `${Math.abs(gap)}% ${gap > 0 ? "above" : "below"} that`}.`
    : "");
  const tested = status.accuracy[plot.zone];
  $("reliability").textContent = tested
    ? `On ${number(tested.sales_tested)} sales from the past year with this zoning, the middle missed by ${Math.round(tested.median_error * 100)}% in the typical case, and ${Math.round(tested.price_inside_range * 100)}% of prices fell inside the range.`
    : "The accuracy for this zoning hasn't been measured.";
  warnIfStale(value.comparables);
  $("comparables").replaceChildren(...value.comparables.map(({ sale, distance, price_m2 }) => {
    const line = document.createElement("tr");
    for (const text of [sale.sold_on, `${number(sale.price_pln)} zł`, `${number(sale.area_m2)} m²`,
      `${number(price_m2)} zł`, `${(distance / 1000).toFixed(1)} km`]) {
      line.insertCell().textContent = text;
    }
    return line;
  }));
  $("result").scrollIntoView({ block: "nearest" });
}

function warnIfStale(comparables) {
  const used = new Set(comparables.map(({ sale }) => sale.commune.slice(0, 4)));
  const old = Object.entries(status.counties).filter(([code, county]) =>
    used.has(code) && daysSince(county.newest_sale) > STALE_DAYS);
  $("stale").hidden = !old.length;
  $("stale").textContent = old.map(([, county]) =>
    `The newest sale available for ${county.name} is from ${county.newest_sale}. Prices may have moved since.`).join(" ");
}

async function load(name) {
  const response = await fetch(`data/${name}`);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

$("find").addEventListener("click", findParcel);
$("parcel").addEventListener("keydown", (event) => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  findParcel();
});
$("plot").addEventListener("input", () => { $("result").hidden = true; });
$("plot").addEventListener("submit", (event) => {
  event.preventDefault();
  showValue();
});

drawMap();
try {
  const [data, summary] = await Promise.all([load("sales.json"), load("status.json")]);
  sales = readSales(data);
  status = summary;
  $("freshness").textContent = `${number(sales.length)} land sales, read from the register on ${status.read_on}.` +
    (daysSince(status.read_on) > LATE_DAYS ? " The weekly update is late, so newer sales are missing." : "");
  $("value").disabled = false;
} catch {
  $("freshness").textContent = "The sale prices could not be loaded. Try again later.";
}
