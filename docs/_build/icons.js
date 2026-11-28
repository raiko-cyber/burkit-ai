
const React = require("react"); const RDS = require("react-dom/server");
const fa = require("react-icons/fa6"); const gi = require("react-icons/gi"); const fs = require("fs");
const map = { robot: fa.FaRobot, file: fa.FaFileLines, scale: fa.FaScaleBalanced, shield: fa.FaShieldHalved,
  search: fa.FaMagnifyingGlass, list: fa.FaListCheck, link: fa.FaLink, cubes: fa.FaCubes, gauge: fa.FaGaugeHigh, lock: fa.FaLock,
  gavel: fa.FaGavel, db: fa.FaDatabase, bullseye: fa.FaBullseye, bulb: fa.FaLightbulb, warn: fa.FaTriangleExclamation,
  code: fa.FaCode, eye: fa.FaEye, music: fa.FaMusic, users: fa.FaUsers, globe: fa.FaGlobe, grad: fa.FaGraduationCap,
  drone: gi.GiDeliveryDrone, check: fa.FaCircleCheck, layers: fa.FaLayerGroup, flask: fa.FaFlask, chart: fa.FaChartColumn,
  arrowR: fa.FaArrowRight, flag: fa.FaFlag, server: fa.FaServer, brain: fa.FaBrain, equals: fa.FaEquals, clock: fa.FaClock };
fs.mkdirSync("icons", { recursive: true });
for (const [k, C] of Object.entries(map)) {
  fs.writeFileSync("icons/" + k + ".svg", RDS.renderToStaticMarkup(React.createElement(C, { color: "#FFFFFF", size: 256 })));
  if (k === "arrowR") fs.writeFileSync("icons/arrowR_navy.svg", RDS.renderToStaticMarkup(React.createElement(C, { color: "#5B7A99", size: 256 })));
}
console.log(Object.keys(map).length);
