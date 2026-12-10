# Live Production Smoke Test Report — Exam Studio v1.3.0

- **Target URL:** `https://<production-worker>.workers.dev`
- **Worker Version ID:** `62c53de7-132a-415e-a41a-9554db6841f0`
- **Executed At (UTC):** `2026-12-10T00:17:54.973Z`
- **Browser Engine:** Google Chrome headless (Desktop `1440×900` & Mobile emulation `390×844`, clean ephemeral Guest context — zero writes to production D1).
- **Browser Limitation Statement:** Only Chromium desktop and Chromium mobile emulation were executed automatically. Real Safari/iPhone, Firefox, and Edge were NOT verified here.

## Runtime Cleanliness

| Metric | Result |
| --- | :---: |
| Console errors | **`0`** |
| Uncaught page errors | **`0`** |
| Unexpected HTTP 4xx/5xx responses | **`0`** |
| `/api/sync/*` requests in Guest Mode | **`0`** |
| Browser `200 application/pdf` loads verified | **`5`** |

## Functional, Action-Bar & PDF.js Checks

| Check | Result | Details |
| --- | :---: | --- |
| Home page 4 subjects (`IT3190`, `IT3180`, `IT3120`, `IT3100`) | **PASS** | `homeHas4Subjects=True`, `homeOverflowX=0px` |
| Desktop `IT3100` Sticky TOP Action Bar (10 transitions) | **PASS** | `ΔX=0px`, `ΔY=0px`, `aboveStem=10/10`, `belowFold=0` |
| Desktop `IT3100` quickbar height (`UX-002`) | **PASS** | `36px` (single horizontal strip) |
| Desktop `IT3190` Sticky TOP Action Bar (10 transitions) | **PASS** | `ΔX=0px`, `ΔY=0px`, `aboveStem=10/10`, `belowFold=0` |
| Guest draft persistence across page reload | **PASS** | `checked=True`, `urlStable=True` |
| Live PDF.js `<canvas>` — `IT3100` split-pane | **PASS** | `{'attrW': 512, 'attrH': 724, 'cssW': 513, 'cssH': 724}` |
| Live PDF.js `<canvas>` — `IT3190` split-pane | **PASS** | `{'attrW': 514, 'attrH': 665, 'cssW': 514, 'cssH': 665}` |
| Live PDF.js `<canvas>` — `IT3180` split-pane | **PASS** | `{'attrW': 513, 'attrH': 363, 'cssW': 514, 'cssH': 363}` |
| Live PDF.js `<canvas>` — `IT3120` split-pane | **PASS** | `{'attrW': 514, 'attrH': 665, 'cssW': 514, 'cssH': 665}` |
| Live PDF.js `<canvas>` — `IT3100` optimized `m002?page=5` | **PASS** | `{'attrW': 1161, 'attrH': 821, 'cssW': 1162, 'cssH': 821}` |
| Withheld `IT3100 m050` clean unavailable UI (`0` 404 PDF fetch) | **PASS** | `withheldM050TextOk=True` |
| `IT3100` question type routes (`multiple_choice`, `short_answer`, `written_code`) | **PASS** | All `true` |
| `IT3100` Mock Exam simulated setup, closed-book runner & submit | **PASS** | `simulatedBadge=true`, `closedBookNoCheckBtn=true`, `resultRendered=true` |
| All 8 secondary routes (`roadmap`, `flashcards`, `cheatsheet`, `mistakes`, `library`, `settings`, `privacy`, `terms`) | **PASS** | All `overflowX=0px`; `settingsHasGoogleLogin=true` |
| Mobile `390×844` Home & Practice fixed-bottom action bar (10 transitions) | **PASS** | `homeOverflowX=0px`, `practiceOverflowX=0px`, `fixedCount=10/10`, `ΔX=0px`, `ΔY=0px`, `belowFold=0` |

## Live Production Screenshots (`docs/v1.3/release/screenshots/`, `11` zero-PII files)

- `01-prod-home-desktop.png`
- `02-prod-it3100-practice-desktop.png`
- `03-prod-it3100-split-pane-pdf.png`
- `04-prod-it3100-m002-p5-pdf.png`
- `05-prod-it3190-split-pane-pdf.png`
- `06-prod-it3180-split-pane-pdf.png`
- `07-prod-it3120-split-pane-pdf.png`
- `08-prod-it3100-mock-results.png`
- `09-prod-settings-auth-ready.png`
- `10-prod-home-mobile.png`
- `11-prod-it3100-practice-mobile.png`
