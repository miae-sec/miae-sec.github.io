# Canadian Aerospace Internships maintenance

The tracker publishes the student-facing table in the final section of the root [README](../README.md). Position titles link to verified official applications or postings. Coverage is limited to the enabled employers in the [source registry](../internship_data/sources.json).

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

The refresh discovers new requisitions on the enabled boards listed here. Maintainers expand the registry by verifying employers' sources and adding or enabling their entries. The regional audit verified official application routes with current non-internship requisitions where available. Anodyne's board returned a verified empty list.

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
| Rise Air | [Rippling hosted board](https://riseair.ca/about-and-support/careers/) | Checked the Saskatchewan board and verified a Saskatoon application route |
| Air Tindi | [BambooHR](https://airtindi.com/careers/) | Checked the Northwest Territories board and verified a Yellowknife application route |
| GHGSat | [BambooHR](https://www.ghgsat.com/careers/) | Checked the Montréal-based employer's global board. The current openings sampled were outside Canada. |
| StandardAero | [Oracle Candidate Experience](https://standardaero.com/careers/) | Checked the complete global board and verified applications in Winnipeg, Manitoba and Slemon Park, Prince Edward Island. Published two Winnipeg internships and held two more for review. |
| Apex Industries | [JazzHR careers widget](https://www.apexindustries.com/hr/) | Checked the Moncton board and verified an application in the Aerospace Component Manufacturing Group. The provider board includes other divisions, which are outside this source's scope. |

Employer discovery starts with the [AIAC member directory](https://aiac.ca/membership/member-directory/) and regional directories for [British Columbia](https://bcaerospacecareers.ca/aerospace-industry-in-bc/company-directory/), [Saskatchewan](https://sasktrade.com/wp-content/uploads/2025/05/Aerospace-Directory.pdf), [Manitoba](https://mbaerospace.ca/about-us/our-members/), [Ontario](https://theoac.ca/page/Board_of_Directors), [Québec](https://aeromontreal.ca/en/membres/), [Atlantic Canada](https://ac-ada.ca/members/), and [northern operators](https://natacanada.org/operator-members/). The tracker takes job evidence from employer-controlled sources.

The registry has enabled sources with documented operations or postings in **AB, BC, MB, NB, NL, NS, NT, ON, PE, QC, SK, and YT**. Each refresh shows completed and enabled source counts for all 13 jurisdictions. The reporting uses registry coverage separately from work locations in actual postings. A region with a completed check can still have no qualifying openings. Most regions rely on one board.

**Nunavut remains a monitoring gap.** Canadian North links to a UKG board whose crawler rules disallow collection. Calm Air and Keewatin Air's Dayforce vacancy searches returned HTTP 403. Air Nunavut's available employer page content describes a future-opportunities résumé pool. The Kenn Borek Air and Nasittuq provider crawler rules could not be verified. These leads are documented as disabled sources in [sources.json](../internship_data/sources.json).

Disabled employers stay in [sources.json](../internship_data/sources.json) with individual reasons. The important remaining blocks include:

- Bombardier, Cascade Aerospace and IMP Aerospace & Defence use routes with crawler restrictions on the application flow. Bombardier's advertised RSS also exposed a limited set of jobs.
- MDA Space, CAE, Pratt & Whitney Canada, Airbus Canada, KF Aerospace, De Havilland Canada, Perimeter Aviation, Boeing, Calian Space and PAL Aerospace need further proof of complete collection, a working requisition-specific application route, or aerospace division attribution.
- CMC Electronics returned a challenge response to the local client. MDS Coating Technologies points to Indeed. Avmax's linked board did not expose a complete, verifiable listing and live application.

## Add an employer

1. Find the employer's careers page and follow its public career-board or requisition link. Confirm crawler access and verify the official application route.
2. Add a unique `id`, `name`, and `careers_url` to [sources.json](../internship_data/sources.json). Choose the matching `collector` and set `board` to the verified official board URL. Record directory provenance and known operations in `discovered_via` and `coverage_regions`. These fields describe source coverage and never decide a role's work location.
3. Set `aerospace_evidence_url` when the whole employer qualifies. For a diversified employer, use `aerospace_divisions` to map exact hiring department or team names to official evidence. An optional `paid_policies` entry can confirm pay when an official policy expressly covers the role. Use exact `commitments` and `divisions` arrays, an official `url`, and a short evidence excerpt. An explicit unpaid posting takes precedence.
4. For a new platform, register its collector in [refresh.py](../internship_tracker/refresh.py). Test complete discovery, including pagination if applicable, stable requisition identity, direct application checks, closure, and temporary failures. Keep `enabled` false with a `reason` until the collection route has been verified.
5. Enable the source, run the local tests and refresh, and inspect the generated table, summary, and review file. A verified employer remains enabled when it has zero vacancies.

Lever, hosted Rippling and Oracle Candidate Experience use paginated public results. Greenhouse and BambooHR inventories are checked against their reported totals. Apex uses the unpaginated JazzHR openings list and its requisition-specific form. NordSpace uses the public Collage embed, Wyvern uses its HiringThing-powered Rippling ATS list, and Maritime Launch Services exposes current requisitions on its careers page. [Lever Postings API](https://github.com/lever/postings-api), [Greenhouse Job Board API](https://docs.greenhouse.io/job-board)

## Data and verification

- [listings.json](../internship_data/listings.json) records links, stable IDs, first-seen and last-verified dates, location codes, discipline evidence and pay evidence. The archive retains removed listings and the reasons they left the table. The table sorts newest first.
- The README uses fixed-size PNG badges with the full academic program name in the image and alt text. [publication.py](../internship_tracker/publication.py) generates them using the palette in `style.css` and removes unused generated images.
- Every published row requires an identifiable position and employer, a verified Canadian work location, a work term, and at least one supported university program. The tracker reads the full official posting and uses the verified employer for the source if the posting omits a company name. The English and French taxonomy is in [disciplines.py](../internship_tracker/disciplines.py). Each label keeps its source excerpt and link, with `explicit_education` for programs named in education criteria and `relevance` for programs supported by the title or substantive duties. A row goes to review when the official evidence supports no program.
- The tracker publishes eligible internships with confirmed or undisclosed pay and excludes explicitly unpaid roles. `Paid – amount TBD` means the employer confirmed pay without a figure. `Not disclosed` means the tracker found no confirmation and stored no pay evidence. The weekly report lists these published roles separately. Previously withheld pay-unknown records are checked again before publication.
- [review.json](../internship_data/review.json) holds candidate URLs, missing required fields and last-verified dates. The refresh retries these requisitions independently of discovery. The weekly summary reports withheld roles and counts each missing field. One role can contribute to several field counts. A public row can show several verified Canadian work locations. Bare `CA`, missing location fields and employer office addresses supply no evidence of a Canadian work location.
- The weekly status distinguishes completed employer checks, failed or incomplete checks, disabled sources, and checked employers with zero qualifying openings. The regional count shows completed checks out of enabled sources and flags places without an enabled source or without a completed check. A failed board scan can conceal an unknown number of roles. Pay-unknown counts describe verified listings. The published breakdown counts a multi-province role once in each eligible region and reports nationwide remote and unspecified Canadian locations separately.
- Location screening uses the full posting for each internship candidate. This lets explicit Canadian remote eligibility qualify a posting even when the board summary only names a foreign office. Province abbreviations are supported in Canadian addresses or with confirmed Canadian country context. Province-limited remote work retains the province code.
- The tracker rechecks the posting and its application independently of discovery. It follows available same-requisition replacements, evaluates explicit deadlines, and recognizes closure messages in English and French. Timeouts, unexpected markup and incomplete scans preserve existing listings and mark them pending. It reads the form or application instructions without submitting an application.
- The work term comes from the advertised season or the student's stated start date. When a role specifies only a start month, January–April is Winter, May–August is Summer, and September–December is Fall. The tracker preserves explicit Spring and combined Spring/Summer terms.

## Run and monitor GitHub Actions

1. Push the tracker branch and have a maintainer merge it into the default branch, currently `main`. Confirm that **Settings → Actions → General** permits Actions and the official checkout and Python setup actions. The [tracker workflow](../.github/workflows/internship-tracker.yml) must be on the default branch for manual and scheduled runs.
2. With repository write access, open **Actions → Refresh Canadian aerospace internships → Run workflow**, select `main`, and click **Run workflow** again. [GitHub's manual workflow instructions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
3. Open the run and inspect the test, **Discover and revalidate internships**, and **Commit README, data and badge changes** steps. The refresh log names incomplete sources and pending requisition checks. A completed run can publish a partial result with the last successful refresh date preserved. Compare that date with **Last attempted refresh** in the README and check the resulting commit. [Viewing workflow run history](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-workflow-run-history)
4. If publication fails, inspect the commit step for a permission error, branch rule rejection, or a concurrent update to the branch. Rerun from the branch tip after resolving the conflict. If branch rules require review, run the tracker locally and submit the generated README, data, and badge changes in a normal pull request. The workflow uses the job's `GITHUB_TOKEN` and a normal push, subject to repository permissions and branch protections.
5. The configured schedule is **Monday at 12:17 UTC** (`17 12 * * 1`). If the workflow is disabled, including after 60 days of inactivity in a public repository, open **Actions → Refresh Canadian aerospace internships → Enable workflow**. Confirm a manual run and check the Actions history for the next scheduled run. [Re-enabling workflows](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) · [Schedule reference](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
