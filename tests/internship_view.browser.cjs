const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { after, before, test } = require("node:test");
const { chromium } = require("playwright-core");

const root = path.join(__dirname, "..");
const url = process.env.MIAE_PREVIEW_URL || "http://127.0.0.1:8765/internships/";
const readme = fs.readFileSync(path.join(root, "README.md"), "utf8");
const liveData = JSON.parse(fs.readFileSync(path.join(root, "internship_data/listings.json"), "utf8"));
const pagesDataset = "https://raw.githubusercontent.com/miae-sec/miae-sec.github.io/main/internship_data/listings.json";
const executablePath = process.env.MIAE_BROWSER || (process.platform === "darwin"
  ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" : "/usr/bin/chromium");

let browser;
before(async () => { browser = await chromium.launch({ executablePath }); });
after(async () => { await browser?.close(); });

const locations = {
  toronto: {
    "region:ON": { label: "Ontario", group: "Province or territory" },
    "city:toronto:ON": { label: "Toronto, Ontario", group: "City" },
  },
  edmonton: {
    "region:AB": { label: "Alberta", group: "Province or territory" },
    "city:edmonton:AB": { label: "Edmonton, Alberta", group: "City" },
  },
  ottawa: {
    "region:ON": { label: "Ontario", group: "Province or territory" },
    "city:ottawa:ON": { label: "Ottawa, Ontario", group: "City" },
  },
  montreal: {
    "region:QC": { label: "Québec", group: "Province or territory" },
    "city:montreal:QC": { label: "Montréal, Québec", group: "City" },
  },
  remote: { remote: { label: "Remote – Canada", group: "Remote" } },
};

function row(title, company, discipline, options) {
  return {
    title, company, disciplines: discipline, location_filters: options,
    location: Object.values(options).filter(value => value.group !== "Province or territory")
      .map(value => value.label).join("; "),
    listing_url: `https://example.test/jobs/${title.replaceAll(" ", "-")}/apply`,
  };
}

const listings = {
  multi: row("Avionics Design Intern", "Rocket Lab Corporation",
    ["Electrical Engineering", "Mechanical Engineering"], { ...locations.toronto, ...locations.edmonton }),
  mechanical: row("Mechanical Design Intern", "Rocket Lab Corporation",
    ["Mechanical Engineering"], locations.ottawa),
  data: row("Data Science Intern", "Wyvern",
    ["Data Science", "Mathematics", "Computer Science"], { ...locations.edmonton, ...locations.remote }),
  electrical: row("Electrical Technician Intern", "Fixture Aerospace",
    ["Electrical Engineering"], { ...locations.montreal, ...locations.toronto }),
};

async function fixturePage() {
  const page = await browser.newPage();
  await page.route("**/internship_data/listings.json", route => route.fulfill({
    json: { ...liveData, listings, presentation: { ...liveData.presentation, listing_order: Object.keys(listings) } },
  }));
  await page.goto(url);
  await page.getByText("4 of 4 internships", { exact: true }).waitFor();
  return page;
}

async function select(page, category, ...values) {
  const control = page.locator(`[data-filter="${category}"]`);
  if (!(await control.evaluate(node => node.open))) await control.locator("summary").click();
  for (const value of values) await control.getByRole("checkbox", { name: value, exact: true }).check();
}

async function visible(page, expectedTitles) {
  await page.getByText(`${expectedTitles.length} of 4 internships`, { exact: true }).waitFor();
  const titles = page.locator('tbody tr:visible td[data-field="title"] a');
  assert.deepEqual(await titles.allTextContents(), expectedTitles);
}

test("location, discipline and company filters work independently and together", async () => {
  const page = await fixturePage();
  const clear = page.getByRole("button", { name: "Clear filters" });
  const all = Object.values(listings).map(record => record.title);
  await visible(page, all);

  await select(page, "location", "Edmonton, Alberta");
  await visible(page, [listings.multi.title, listings.data.title]);
  await clear.click();
  await select(page, "location", "Québec", "Remote – Canada");
  await visible(page, [listings.data.title, listings.electrical.title]);
  await clear.click();

  await select(page, "discipline", "Mathematics");
  await visible(page, [listings.data.title]);
  await select(page, "discipline", "Computer Science");
  await visible(page, [listings.data.title]);
  await clear.click();

  await select(page, "company", "Rocket Lab Corporation");
  await visible(page, [listings.multi.title, listings.mechanical.title]);
  await clear.click();

  await select(page, "location", "Ontario");
  await select(page, "discipline", "Electrical Engineering", "Mechanical Engineering");
  await select(page, "company", "Rocket Lab Corporation");
  await visible(page, [listings.multi.title, listings.mechanical.title]);

  await clear.click();
  await visible(page, all);
  await select(page, "location", "Remote – Canada");
  await select(page, "company", "Rocket Lab Corporation");
  await visible(page, []);
  assert.equal(await page.getByRole("heading", { name: "No matching internships" }).isVisible(), true);
  await clear.click();
  await visible(page, all);
  await page.close();
});

test("the filters and position links are keyboard accessible", async () => {
  const page = await fixturePage();
  const summary = page.locator('[data-filter="location"] summary');
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  assert.equal(await summary.evaluate(node => node === document.activeElement), true);
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  const alberta = page.getByRole("checkbox", { name: "Alberta", exact: true });
  assert.equal(await alberta.evaluate(node => node === document.activeElement), true);
  await page.keyboard.press("Space");
  await visible(page, [listings.multi.title, listings.data.title]);
  await page.keyboard.press("Escape");
  assert.equal(await summary.evaluate(node => node === document.activeElement && !node.parentElement.open), true);

  await page.keyboard.press("Tab"); // Discipline
  await page.keyboard.press("Tab"); // Company
  await page.keyboard.press("Tab"); // Clear filters
  await page.keyboard.press("Enter");
  await visible(page, Object.values(listings).map(record => record.title));
  await page.keyboard.press("Tab"); // Scroll region
  await page.keyboard.press("Tab"); // First position title
  const first = page.getByRole("link", { name: listings.multi.title });
  assert.equal(await first.evaluate(node => node === document.activeElement), true);
  await page.route(listings.multi.listing_url, route => route.fulfill({ body: "Employer application fixture" }));
  await page.keyboard.press("Enter");
  await page.waitForURL(listings.multi.listing_url);
  await page.close();
});

test("the real data matches the README links and fits small screens", async () => {
  const rows = liveData.presentation.listing_order.map(key => liveData.listings[key]);
  assert.ok(rows.length);
  const page = await browser.newPage({ viewport: { width: 1440, height: 930 } });
  await page.goto(url);
  await page.getByText(`${rows.length} of ${rows.length} internships`, { exact: true }).waitFor();
  assert.equal(await page.getByRole("columnheader").count(), liveData.presentation.columns.length);
  for (const row of rows) {
    assert.ok(readme.includes(`](${row.listing_url})`));
    const link = page.getByRole("link", { name: row.title, exact: true });
    assert.equal(await link.getAttribute("href"), row.listing_url);
    const browserRow = link.locator("xpath=ancestor::tr");
    const labels = await browserRow.locator(".discipline-badge").allTextContents();
    assert.deepEqual(labels.map(label => label.replaceAll("\n", " ")), row.disciplines);
    for (const label of row.disciplines) {
      assert.ok(readme.includes(`![${label}](${liveData.presentation.discipline_badges[label].image})`));
    }
  }
  const choices = await page.locator('[data-filter="discipline"] input').evaluateAll(inputs => inputs.map(input => input.value));
  assert.deepEqual(choices.sort(), [...new Set(rows.flatMap(row => row.disciplines))].sort());
  for (const obsolete of ["Quality Engineering", "Manufacturing Engineering", "Geographic Information Systems (GIS)",
    "GIS", "Python", "Testing", "Manufacturing", "Machine Learning", "Business Development"]) {
    assert.ok(!choices.includes(obsolete), obsolete);
  }
  const badges = await page.locator(".discipline-badge").evaluateAll(nodes => nodes.map(node => {
    const box = node.getBoundingClientRect();
    const style = getComputedStyle(node);
    const range = document.createRange();
    range.selectNodeContents(node);
    const ink = [...range.getClientRects()].filter(rect => rect.width > 0);
    return {
      size: [box.width, box.height, style.fontSize, style.padding],
      lines: ink.length,
      inBounds: ink.every(rect => rect.left >= box.left && rect.right <= box.right &&
        rect.top >= box.top && rect.bottom <= box.bottom),
    };
  }));
  assert.ok(badges.some(badge => badge.lines === 1) && badges.some(badge => badge.lines === 2));
  for (const badge of badges) {
    assert.deepEqual(badge.size, [150, 42, "13px", "5px 8px"]);
    assert.ok(badge.inBounds);
  }
  const badgeAssets = await page.evaluate(async paths => Promise.all(paths.map(async path => {
    const image = new Image();
    image.src = new URL(`../${path}`, document.baseURI).href;
    await image.decode();
    return [image.naturalWidth, image.naturalHeight];
  })), Object.values(liveData.presentation.discipline_badges).map(badge => badge.image));
  assert.ok(badgeAssets.every(([width, height]) => width === 150 && height === 42));
  if (process.env.MIAE_DESKTOP_PNG) await page.screenshot({ path: process.env.MIAE_DESKTOP_PNG });
  for (const width of [390, 320]) {
    await page.setViewportSize({ width, height: 860 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
    const cells = page.locator("tbody tr").first().getByRole("cell");
    assert.equal(await cells.count(), liveData.presentation.columns.length);
    for (const cell of await cells.all()) {
      const box = await cell.boundingBox();
      assert.ok(box && box.x >= 0 && box.x + box.width <= width);
      assert.equal(await cell.locator(".mobile-label").isVisible(), true);
    }
  }
  if (process.env.MIAE_MOBILE_PNG) await page.screenshot({ path: process.env.MIAE_MOBILE_PNG });
  await page.close();
});

test("the README destination loads the Pages shell and picks up weekly dataset changes", async () => {
  const page = await browser.newPage();
  await page.route("https://miae.ca/**", route => {
    const pathname = new URL(route.request().url()).pathname;
    const file = pathname === "/internships/" ? "internships/index.html" : pathname.slice(1);
    return route.fulfill({ path: path.join(root, file) });
  });
  const firstOrder = liveData.presentation.listing_order;
  let order = firstOrder;
  await page.route(pagesDataset, route => route.fulfill({
    headers: { "access-control-allow-origin": "*" },
    json: { ...liveData, presentation: { ...liveData.presentation, listing_order: order } },
  }));
  const destination = readme.match(/\[Filter internships by location, discipline, or company →\]\((https:[^)]+)\)/)[1];
  assert.equal(destination, "https://miae.ca/internships/");
  await page.goto(destination);
  await page.getByText(`${firstOrder.length} of ${firstOrder.length} internships`, { exact: true }).waitFor();

  order = order.slice(1);
  await page.reload();
  await page.getByText(`${order.length} of ${order.length} internships`, { exact: true }).waitFor();
  const destinations = await page.locator('tbody td[data-field="title"] a').evaluateAll(links => links.map(link => link.href));
  assert.deepEqual(destinations, order.map(id => liveData.listings[id].listing_url));
  await page.close();
});

test("dataset failures have a distinct state from a valid empty dataset", async () => {
  const page = await browser.newPage();
  const pattern = "**/internship_data/listings.json";
  await page.route(pattern, route => route.fulfill({ status: 404 }));
  await page.goto(url);
  await page.getByText("The internship listings could not be loaded.", { exact: true }).waitFor();
  assert.ok(await page.getByRole("alert").isVisible());
  assert.ok(await page.locator("#empty-state").isHidden());
  assert.ok(await page.getByRole("form", { name: "Filter internships" }).isHidden());

  await page.unroute(pattern);
  await page.route(pattern, route => route.fulfill({
    json: { ...liveData, listings: {}, presentation: { ...liveData.presentation, listing_order: [] } },
  }));
  await page.reload();
  await page.getByRole("heading", { name: "No verified internships this week" }).waitFor();
  assert.ok(await page.getByRole("alert").isHidden());
  assert.ok(await page.getByRole("form", { name: "Filter internships" }).isVisible());
  await page.close();
});
