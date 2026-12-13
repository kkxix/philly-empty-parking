// Site settings for Observable Framework. See https://observablehq.com/framework/config
export default {
  title: "Philadelphia's Empty Parking",

  // The five sections of the report, in reading order (one Markdown file each in src/).
  pages: [
    {name: "1. The project", path: "/"},
    {name: "2. Finding parking lots", path: "/lots"},
    {name: "3. Counting cars", path: "/occupancy"},
    {name: "4. Persistently empty parking", path: "/empty-parking"},
    {name: "5. What could go there", path: "/potential"}
  ],
  pager: true,      // "next / previous" links at the bottom of each page
  toc: true,        // table of contents for the page's sections, on the right
  theme: ["air", "near-midnight"],   // light and dark themes, following the reader's system setting
  footer: "MUSA final project · AI for Urban Sustainability · Imagery: City of Philadelphia via PASDA",
  root: "src"
};
