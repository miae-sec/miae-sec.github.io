# Canadian Aerospace Internships maintenance

The student-facing table is the final section of the root [README](../README.md). Coverage is limited to the enabled employers in the [source registry](../internship_data/sources.json).

## Refresh locally

Run these commands from the repository root on macOS or Linux using Python 3.12.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-internships.txt
python -m pytest -q
python -m internship_tracker refresh
```

The GitHub workflow runs the same tests and refresh command. If a macOS Python installation lacks a CA bundle and the HTTPS checks report a certificate error, use the system bundle with `SSL_CERT_FILE=/etc/ssl/cert.pem python -m internship_tracker refresh`.

The README section is already set up in this branch. On a fresh README, run `python -m internship_tracker setup` once. The command appends the section or reuses an existing final section. A refresh requires exactly one correctly ordered pair of markers and changes only the content between them. If this check fails, repair the markers in the last section and rerun. The heading and earlier website documentation are outside the generated region.

## Filter view on GitHub Pages

The filter view lives at `internships/index.html`. Both views use the same ordered records in `internship_data/listings.json`, including the verified application link and every academic program and Canadian work location. The site's `style.css` provides the brand colors. The refresh generates fixed-size badge images, line breaks, and browser styles from the same dimensions in [publication.py](../internship_tracker/publication.py). It removes unused generated badge images.

GitHub Pages is enabled and its `miae-sec.github.io` address redirects to `miae.ca`. The public `/internships/` route returns 404 while the page and dataset are only on `internship-scraper`. The latest Pages deployment was from `main`. To publish the repair, push the corrected branch and have a maintainer merge it into `main`, including both the page and dataset. Keep the existing source and custom domain in **Settings → Pages → Build and deployment**. After **Actions → pages build and deployment** succeeds, open [the filter page](https://miae.ca/internships/) and check that the match count appears and a filter changes the results. [GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

The page on `miae.ca` reads the public `main` branch dataset on each load. Scheduled workflow commits can update both views without a new Pages build. Previews on other origins load the dataset relative to the page, so the assets and data resolve under a preview subpath. A loading error has its own state. [GitHub Pages build behavior](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#triggering-a-build-with-a-custom-workflow)

From the repository root, start the local server with `python3 -m http.server 8765 --bind 127.0.0.1` and open <http://127.0.0.1:8765/internships/>. With Chrome or Chromium installed, run the browser checks in a second terminal. Set `MIAE_BROWSER` to the executable path if it differs from the default.

```sh
npm install --prefix /tmp/miae-browser-qa playwright-core
NODE_PATH=/tmp/miae-browser-qa/node_modules node --test tests/internship_view.browser.cjs
```

## Coverage audit

A live replay of the previous configuration on November 28, 2026 checked **three of eight registered employers**. All three used Lever. The request used `mode=json`, `limit=25`, and advancing `skip` offsets with no geographic query filter. Telesat required multiple pages. The five disabled boards were outside that run.

| Employer checked | Vacancies | Outside internship scope | Excluded by location | Withheld for unknown pay | Failed requisition checks | Published |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kepler Communications | 14 | 13 | 0 | 0 | 0 | 1 |
| Telesat | 50 | 50 | 0 | 0 | 0 | 0 |
| Jet Support Services | 20 | 20 | 0 | 0 | 0 | 0 |
| **Total** | **84** | **83** | **0** | **0** | **0** | **1** |

The single published role was in Toronto. The audit found no Québec-only search filter. The main coverage loss came from monitoring only three employer boards. The previous location parser could miss a label such as `Toronto, CAN` when there was no structured country code. The old pay rule also withheld otherwise eligible postings whose compensation was undisclosed. That rule withheld zero jobs in this baseline run.

## Employer coverage

These are the weekly sources. The live checks on November 28, 2026 used employer pages to establish each board and verified active requisition and application routes. Air North, Maritime Launch Services, and Canada Rocket Company had no qualifying placements and were checked with a current non-internship sample. Anodyne's board returned a verified empty list. Canada Rocket Company's active requisition and application verified the same Rippling platform.

| Employer | Official source | Result |
| --- | --- | --- |
| Kepler Communications | [Lever](https://kepler.space/careers/) | One Toronto listing |
| Telesat | [Lever](https://www.telesat.com/careers/jobs/) | Checked and found no qualifying openings |
| Jet Support Services | [Lever](https://jetsupport.com/careers/) | Checked and found no qualifying openings |
| Rocket Lab Corporation | [Greenhouse through Rocket Lab Careers](https://rocketlabcorp.com/careers/positions/filter/?location=Toronto,+CAN) | Five Toronto listings. The global board also had U.S. and other foreign-only placements. |
| Wyvern | [Rippling ATS/HiringThing](https://www.wyvern.space/company/join-us) | One Edmonton listing. The tracker uses the current ATS list, which omits an older internship still linked on the marketing careers page. |
| NordSpace | [Collage public careers embed](https://www.nordspace.com/careers) | Two Markham internships are under review because the postings give a duration without a work season or start date. The board also carried non-internship postings in Newfoundland and Labrador. |
| Air North | [Greenhouse](https://flyairnorth.com/careers) | Checked Yukon postings and found no qualifying openings |
| Maritime Launch Services | [Employer careers page](https://www.maritimelaunch.com/careers) | Checked Nova Scotia postings and found no qualifying openings. Application instructions are published on each requisition. |
| Anodyne Electronics Manufacturing | [Rippling hosted board](https://www.aem-corp.com/careers/) | Checked the Kelowna employer's board and found zero current vacancies |
| Canada Rocket Company | [Rippling hosted board](https://www.canadarocketcompany.com/) | Checked Toronto postings and found no qualifying openings |

Employer discovery starts with the [AIAC member directory](https://aiac.ca/membership/member-directory/) and regional directories for [British Columbia](https://bcaerospacecareers.ca/aerospace-industry-in-bc/company-directory/), [Saskatchewan](https://sasktrade.com/wp-content/uploads/2025/05/Aerospace-Directory.pdf), [Manitoba](https://mbaerospace.ca/about-us/our-members/), [Ontario](https://theoac.ca/page/Board_of_Directors), [Québec](https://aeromontreal.ca/en/membres/), [Atlantic Canada](https://ac-ada.ca/members/), and [northern operators](https://natacanada.org/operator-members/). The tracker takes job evidence from employer-controlled sources.

**Remaining gaps.** The largest source gaps include Saskatchewan and Manitoba, New Brunswick and Prince Edward Island, and the Northwest Territories and Nunavut. British Columbia, Québec and Atlantic Canada have limited employer coverage. An empty source or provincial count only describes the boards checked that week.

Disabled employers stay in [sources.json](../internship_data/sources.json) with individual reasons. The important remaining blocks include:

- Bombardier, Cascade Aerospace and IMP Aerospace & Defence use routes with crawler restrictions on the application flow. Bombardier's advertised RSS also exposed a limited set of jobs.
- MDA Space, CAE, Pratt & Whitney Canada, Airbus Canada, KF Aerospace, De Havilland Canada, Perimeter Aviation, StandardAero, Boeing, Calian Space, PAL Aerospace and Apex Industries need further proof of complete collection, a working requisition-specific application route, or aerospace division attribution.
- CMC Electronics and Canadian North returned challenge or access-error responses to the local client. MDS Coating Technologies points to Indeed. Avmax's linked board did not expose a complete, verifiable listing and live application.

## Add an employer

1. Find the employer's careers page and follow its public career-board or requisition link. Confirm crawler access and verify the official application route.
2. Add a unique `id`, `name`, and `careers_url` to [sources.json](../internship_data/sources.json). Choose the matching `collector` and set `board` to the verified official board URL. Record directory provenance and known operations in `discovered_via` and `coverage_regions`. These fields describe source coverage and never decide a role's work location.
3. Set `aerospace_evidence_url` when the whole employer qualifies. For a diversified employer, use `aerospace_divisions` to map exact hiring department or team names to official evidence. An optional `paid_policies` entry can confirm pay when an official policy expressly covers the role. Use exact `commitments` and `divisions` arrays, an official `url`, and a short evidence excerpt. An explicit unpaid posting takes precedence.
4. For a new platform, register its collector in [refresh.py](../internship_tracker/refresh.py). Test complete discovery, including pagination if applicable, stable requisition identity, direct application checks, closure, and temporary failures. Keep `enabled` false with a `reason` until the collection route has been verified.
5. Enable the source, run the local tests and refresh, and inspect the generated table, summary, and review file. A verified employer remains enabled when it has zero vacancies.

Lever and the current Rippling hosted boards use paginated public results. The tracker validates Greenhouse's whole-board response against its reported total. NordSpace uses the public Collage embed, Wyvern uses its HiringThing-powered Rippling ATS list, and Maritime Launch Services exposes the current requisitions on its careers page. [Lever Postings API](https://github.com/lever/postings-api), [Greenhouse Job Board API](https://docs.greenhouse.io/job-board)

## Data and verification

- [listings.json](../internship_data/listings.json) records links, stable IDs, first-seen and last-verified dates, location codes, discipline evidence and pay evidence. The archive retains removed listings and the reasons they left the table. The table sorts newest first.
- Every published row requires an identifiable position and employer, a verified Canadian work location, a work term, and at least one supported university program. The tracker reads the full official posting and uses the verified employer for the source if the posting omits a company name. The English and French taxonomy is in [disciplines.py](../internship_tracker/disciplines.py). Each label keeps its source excerpt and link, with `explicit_education` for programs named in education criteria and `relevance` for programs supported by the title or substantive duties. A row goes to review when the official evidence supports no program.
- The tracker publishes eligible internships with confirmed or undisclosed pay and excludes explicitly unpaid roles. `Paid – amount TBD` means the employer confirmed pay without a figure. `Not disclosed` means the tracker found no confirmation and stored no pay evidence. The weekly report lists these published roles separately. Previously withheld pay-unknown records are checked again before publication.
- [review.json](../internship_data/review.json) holds candidate URLs, missing required fields and last-verified dates. The refresh retries these requisitions independently of discovery. The weekly summary reports withheld roles and counts each missing field. One role can contribute to several field counts. A public row can show several verified Canadian work locations. Bare `CA`, missing location fields and employer office addresses supply no evidence of a Canadian work location.
- The weekly status distinguishes completed employer checks, failed or incomplete checks, disabled sources, and checked employers with zero qualifying openings. Counts screen for internship status before work location. The failure counts cover failed checks on known requisitions. A failed scan may conceal an unknown number of roles, which the source status reports separately. Pay-unknown counts describe verified listings, and the published breakdown counts a multi-province role once in each eligible region. Remote Canada and Canada without an identified province have their own buckets.
- The tracker rechecks the posting and its application independently of discovery. It follows available same-requisition replacements, evaluates explicit deadlines, and recognizes closure messages in English and French. Timeouts, unexpected markup and incomplete scans preserve existing listings and mark them pending. It reads the form or application instructions without submitting an application.
- The work term comes from the advertised season or the student's stated start date. When a role specifies only a start month, January–April is Winter, May–August is Summer, and September–December is Fall. The tracker preserves explicit Spring and combined Spring/Summer terms.

## Enable GitHub Actions

1. Commit and push the `internship-scraper` branch to the existing repository, then have a maintainer merge it into the default branch. Include the README, tracker code, data, tests, dependency file, workflow, and filter view files under `internships/`.
2. Open the repository's **Actions** tab. Select **Refresh Canadian aerospace internships**, click **Run workflow**, choose the default branch, and click **Run workflow** again. [GitHub's manual workflow instructions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
3. Verify that the test, refresh, and commit steps pass. If the push is rejected, have a maintainer check whether the repository's Actions policy and branch rules permit this workflow's `GITHUB_TOKEN` to commit to the default branch. Where the rules require a PR, use a local refresh and submit the resulting README, data, and view assets through that process.
4. Scheduled refreshes run from the default branch on Mondays at **12:17 UTC**. The workflow serializes refreshes and commits only when generated output changes. [GitHub's schedule reference](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
