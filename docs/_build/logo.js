
const React = require("react"); const RDS = require("react-dom/server"); const fs = require("fs");
const gi = require("react-icons/gi");
const names = ["GiEagleEmblem", "GiEagleHead", "GiFlyingFlag"].filter(n => gi[n]);
console.log("available:", names.join(","));
function inner(Comp) {
  const svg = RDS.renderToStaticMarkup(React.createElement(Comp, { color: "#FFFFFF" }));
  return svg.replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "");
}
for (const n of ["GiEagleEmblem", "GiEagleHead"]) {
  if (!gi[n]) continue;
  const body = inner(gi[n]);
  // круг: тёмно-синий + золотой контур; иконка 512-сетки ужата и отцентрирована
  const logo = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" width="600" height="600">' +
    '<circle cx="300" cy="300" r="284" fill="#0B1F33" stroke="#FEC50C" stroke-width="22"/>' +
    '<g transform="translate(130,128) scale(0.664)" fill="#FFFFFF">' + body.replace(/stroke="currentColor"/g, "").replace(/fill="currentColor"/g, 'fill="#FFFFFF"') + '</g></svg>';
  fs.writeFileSync("logo_" + n + ".svg", logo);
  fs.writeFileSync("icons/eagle_" + n + ".svg", RDS.renderToStaticMarkup(React.createElement(gi[n], { color: "#FFFFFF", size: 256 })));
}
