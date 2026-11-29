(() => {
  "use strict";

  const main = document.querySelector("main");
  const form = document.querySelector(".filters");
  const controls = [...form.querySelectorAll("[data-filter]")];
  const count = document.getElementById("match-count");
  const date = document.getElementById("refresh-date");
  const region = document.querySelector(".table-scroll");
  const table = region.querySelector("table");
  const body = table.tBodies[0];
  const empty = document.getElementById("empty-state");
  const pending = document.getElementById("pending-note");
  const collator = new Intl.Collator("en-CA", { sensitivity: "base", numeric: true });

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function filterOptions(rows) {
    const locations = new Map();
    const disciplines = new Set();
    const companies = new Set();
    for (const row of rows) {
      for (const [value, option] of Object.entries(row.location_filters)) {
        if (!locations.has(value)) locations.set(value, { value, ...option });
      }
      for (const discipline of row.disciplines) disciplines.add(discipline);
      companies.add(row.company);
    }

    const locationGroups = ["Province or territory", "City", "Remote", "Other locations"];
    const alphabetical = (left, right) => collator.compare(left.label, right.label);
    return {
      location: [...locations.values()].sort((left, right) =>
        locationGroups.indexOf(left.group) - locationGroups.indexOf(right.group) || alphabetical(left, right)),
      discipline: [...disciplines].map(value => ({ value, label: value })).sort(alphabetical),
      company: [...companies].map(value => ({ value, label: value })).sort(alphabetical),
    };
  }

  function fillFilter(control, options) {
    const panel = control.querySelector(".filter-options");
    let group = null;
    for (const option of options) {
      if (option.group && group !== option.group) {
        group = option.group;
        panel.append(element("p", group, "option-group"));
      }
      const input = element("input");
      input.type = "checkbox";
      input.name = control.dataset.filter;
      input.value = option.value;
      const label = element("label", null, "filter-option");
      label.append(input, element("span", option.label));
      panel.append(label);
    }
    if (!options.length) panel.append(element("p", "No options available.", "no-options"));
  }

  function disciplineBadges(labels, styles) {
    const group = element("div", null, "badges");
    for (const label of labels) {
      const style = styles[label];
      const badge = element("span", style?.lines?.join("\n") || label, "discipline-badge");
      for (const property of ["background", "border", "text"]) {
        if (style && /^#[0-9a-f]{6}$/i.test(style[property])) {
          badge.style.setProperty(`--badge-${property}`, style[property]);
        }
      }
      group.append(badge);
    }
    return group;
  }

  function makeRow(row, columns, styles) {
    const tr = element("tr");
    tr.setAttribute("role", "row");
    for (const column of columns) {
      const td = element("td");
      td.setAttribute("role", "cell");
      td.dataset.field = column.field;
      const label = element("span", column.label, "mobile-label");
      label.setAttribute("aria-hidden", "true");
      td.append(label);

      if (column.field === "title") {
        const link = element("a", row.title);
        const destination = new URL(row.listing_url);
        if (destination.protocol !== "https:") throw new Error("Invalid application destination");
        link.href = destination.href;
        const position = element("span");
        position.append(link);
        if (row.pending_recheck) position.append(" †");
        td.append(position);
      } else if (column.field === "disciplines") {
        td.append(disciplineBadges(row.disciplines, styles));
      } else {
        const value = row[column.field];
        td.append(element("span", value == null || value === "" ? "N/A" : value));
      }
      tr.append(td);
    }
    return tr;
  }

  function showListings(data) {
    const { columns, listing_order: order, discipline_badges: badges } = data.presentation;
    if (!Array.isArray(columns) || !columns.length || !Array.isArray(order) || !data.listings || !badges) {
      throw new Error("Invalid internship dataset");
    }
    const rows = order.map(id => data.listings[id]);
    const options = filterOptions(rows);
    const defaults = new Map();
    for (const control of controls) {
      const key = control.dataset.filter;
      defaults.set(key, control.querySelector(".filter-value").textContent);
      fillFilter(control, options[key]);
    }
    for (const column of columns) {
      const heading = element("th", column.label);
      heading.scope = "col";
      heading.dataset.field = column.field;
      heading.setAttribute("role", "columnheader");
      table.tHead.rows[0].append(heading);
    }

    const entries = rows.map(row => ({ row, node: makeRow(row, columns, badges) }));
    body.append(...entries.map(entry => entry.node));

    function update() {
      const selected = {};
      for (const control of controls) {
        const key = control.dataset.filter;
        selected[key] = [...control.querySelectorAll("input:checked")].map(input => input.value);
        const size = selected[key].length;
        control.querySelector(".filter-value").textContent = size ? `${size} selected` : defaults.get(key);
      }
      let matches = 0;
      let needsRecheck = false;
      for (const { row, node } of entries) {
        const includesLocation = !selected.location.length || selected.location.some(
          value => Object.hasOwn(row.location_filters, value));
        const includesDiscipline = !selected.discipline.length || selected.discipline.some(
          value => row.disciplines.includes(value));
        const includesCompany = !selected.company.length || selected.company.includes(row.company);
        const shown = includesLocation && includesDiscipline && includesCompany;
        node.hidden = !shown;
        if (shown) {
          matches += 1;
          needsRecheck ||= Boolean(row.pending_recheck);
        }
      }
      count.textContent = `${matches} of ${rows.length} internships`;
      region.hidden = matches === 0;
      empty.hidden = matches > 0;
      pending.hidden = !needsRecheck;
    }

    form.addEventListener("change", update);
    form.querySelector(".clear-filters").addEventListener("click", () => {
      form.reset();
      update();
    });
    for (const control of controls) {
      control.addEventListener("toggle", () => {
        if (control.open) {
          for (const other of controls) if (other !== control) other.open = false;
        }
      });
      control.addEventListener("keydown", event => {
        if (event.key === "Escape" && control.open) {
          control.open = false;
          control.querySelector("summary").focus();
        }
      });
    }
    for (const eventName of ["click", "focusin"]) {
      document.addEventListener(eventName, event => {
        for (const control of controls) {
          if (control.open && !control.contains(event.target)) control.open = false;
        }
      });
    }

    if (data.last_successful_refresh) {
      const formatted = new Intl.DateTimeFormat("en-CA", { dateStyle: "medium", timeZone: "UTC" })
        .format(new Date(`${data.last_successful_refresh}T00:00:00Z`));
      date.textContent = `Last refreshed ${formatted}`;
      date.hidden = false;
    }
    if (!rows.length) {
      empty.querySelector("h3").textContent = "No verified internships this week";
      empty.querySelector("p").textContent = "Check back after the next weekly refresh.";
    }
    form.hidden = false;
    update();
  }

  const canonical = document.querySelector('link[rel="canonical"]');
  const source = new URL(canonical.href).origin === window.location.origin
    ? main.dataset.liveSource
    : new URL("../internship_data/listings.json", document.baseURI);
  fetch(source, { cache: "no-store" })
    .then(response => {
      if (!response.ok) throw new Error("Listings unavailable");
      return response.json();
    })
    .then(showListings)
    .catch(() => {
      count.textContent = "The internship listings could not be loaded.";
      document.getElementById("load-error").hidden = false;
    });
})();
