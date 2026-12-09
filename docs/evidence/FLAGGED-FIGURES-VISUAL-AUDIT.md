# Flagged Figures Visual Privacy & Border Audit — Exam Studio v1.1.0 (Wave P2.7)

- **Audit Date (UTC):** `2026-12-09` (branch `release/v1.1.0-integration` @ `c765a27`, pre-publication Wave P2.7)
- **Method:**
  1. **Visual pixel-level inspection of `26 / 26` flagged-page PNG crops** originating from flagged `HOLD_PRIVACY` pages (`3` from `it3180-mat-078` p.1–2 + `23` from `it3120-mat-035` p.2–6, 8, 10) conducted across 4 isolated read-only visual batches (6–7 images per batch, all helpers terminated post-report) — checking center content, all 4 margins/corners, faint/rotated background pixels for student/lecturer names, 8-digit MSSV (`20xxxxxx`), emails, phone numbers, signatures, account info, private/tokenized URLs, browser print headers/footers, StuDocu download footer/watermark tokens, Safe Exam Browser (SEB), Quilgo, Moodle/LMS UI chrome, and broken/blank/clipped rendering.
  2. **Bonus visual inspection of `3` additional critical PNGs:** the sole diagram attached to the `6` `HOLD_PRIVACY`-only IT3180 questions (`v11-seb-m72-p28-cls-abcde.png` from `it3180-mat-072` p.28) plus the `2` unreferenced crops from StuDocu-flagged `it3190-mat-016` (`it3190-fig-ck212-p06-01.png`, `it3190-fig-ck212-p07-01.png`).
  3. **Pure-PyMuPDF provenance & URL/watermark bbox overlap audit** across all `197` PNGs linked to the `22` unique `NEEDS_MANUAL_REVIEW` materials (`17` of the `22` materials produce PNG files).
  4. **Zero raw PII:** No personal names, emails, MSSVs, phone numbers, or tokenized URLs were found in any inspected image or written to this report.

---

## 1. Executive Verdict

| Scope | Inspected | `VISUAL_CLEAN` | `NEEDS_RECROP` | `NEEDS_REDACT` | `LOCAL_ONLY` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `it3180-mat-078` flagged pages (p.1–2; StuDocu/email PDF) | **3** | **3** | 0 | 0 | 0 |
| `it3120-mat-035` flagged pages (p.2–6, 8, 10; SEB email/MSSV PDF) | **23** | **23** | 0 | 0 | 0 |
| **Mandatory Wave P2.7 total** | **26** | **26** | **0** | **0** | **0** |
| Bonus: hold-only Q diagram (`it3180-mat-072` p.28) | 1 | 1 | 0 | 0 | 0 |
| Bonus: StuDocu NMR unref crops (`it3190-mat-016` p.6–7) | 2 | 2 | 0 | 0 | 0 |
| **Combined visual total** | **29** | **29** | **0** | **0** | **0** |

> **Result:** **`26 / 26`** mandatory flagged-page crops (and **`3 / 3`** bonus spot-checks) are **`VISUAL_CLEAN`** with `0` PNG non-rendering text metadata chunks, `0` faint background watermarks, `0` SEB/Quilgo/StuDocu/browser-print headers or footers, `0` emails/MSSVs/names/signatures/private URLs, and `0` blank or truncated diagrams. **Note:** Privacy cleanliness of cropped PNGs does *not* by itself grant third-party copyright/redistribution rights; public release still requires Owner authorization in [OWNER-AUTHORIZATION-REQUIRED.md](../deployment/OWNER-AUTHORIZATION-REQUIRED.md).

---

## 2. Complete `26 / 26` Flagged-Page PNG Visual Inspection Table

### 2.1 `it3180-mat-078` (`3 / 3 VISUAL_CLEAN` — source flagged p.1–3: personal email + StuDocu footer/watermark)

| # | Filename | `materialId` | Page | Dimensions | Bytes | Active Pack Refs | Visual Observation | Verdict |
| ---: | --- | --- | :---: | :---: | ---: | --- | --- | :---: |
| 1 | `public/figures/it3180/it3180-fig-m78-p01-01.png` | `it3180-mat-078` | p.1 | `580×452` | 51,783 | *(unreferenced)* | Banking UML Use Case diagram (`Bank User`, `Napas Service`, `Telecom Provider: Viettel/MobiFone/VinaFone`, 7 Vietnamese use cases); RGB, 0 PNG text chunks; tight crop, unclipped; light pixels far from strokes verified uniform `#ffff99` actor-head fill; no PII/StuDocu watermark/chrome. | **`VISUAL_CLEAN`** |
| 2 | `public/figures/it3180/it3180-fig-m78-p02-01.png` | `it3180-mat-078` | p.2 | `579×285` | 17,225 | `it3180-fc-07-006`, `it3180-les-12-design-architecture` | Banking UML Component diagram (`CurrentAccountService`, `Login`, `Authentication`, `BankService`, `NapasService` + 5 lollipop interfaces); RGB, 0 PNG text chunks; tight crop, complete/legible; no PII/StuDocu watermark/chrome. | **`VISUAL_CLEAN`** |
| 3 | `public/figures/it3180/it3180-fig-m78-p02-02.png` | `it3180-mat-078` | p.2 | `681×330` | 23,408 | *(unreferenced)* | Banking UML Class diagram (`User`, `<<abstract>> BankAccount`, `CurrentAccount`, `SavIngAccount` [sic], `LoanAccount`); RGB, 0 PNG text chunks; tight crop, complete/legible; no PII/StuDocu watermark/chrome. | **`VISUAL_CLEAN`** |

### 2.2 `it3120-mat-035` (`23 / 23 VISUAL_CLEAN` — source flagged p.1–6, 8, 10: SEB email/MSSV overlay)

| # | Filename | `materialId` | Page | Dimensions | Bytes | Active Pack Refs | Visual Observation | Verdict |
| ---: | --- | --- | :---: | :---: | ---: | --- | --- | :---: |
| 4 | `public/figures/it3120/it3120-fig-m35-p02-01.png` | `it3120-mat-035` | p.2 | `148×68` | 3,663 | `it3120-q-tt242-002` | Unlabeled black-outlined diamond (rhombus) diagram shape on pure white; RGB, 0 PNG text chunks; slight scaling softness, unclipped, not broken; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 5 | `public/figures/it3120/it3120-fig-m35-p02-02.png` | `it3120-mat-035` | p.2 | `120×58` | 364 | `it3120-q-tt242-002` | Unlabeled black-outlined rectangle diagram shape on pure white; RGB, 0 PNG text chunks; unclipped, not broken; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 6 | `public/figures/it3120/it3120-fig-m35-p02-03.png` | `it3120-mat-035` | p.2 | `115×67` | 3,126 | `it3120-q-tt242-002` | Unlabeled black-outlined oval/ellipse diagram shape on pure white; RGB, 0 PNG text chunks; unclipped, not broken; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 7 | `public/figures/it3120/it3120-fig-m35-p02-04.png` | `it3120-mat-035` | p.2 | `127×63` | 1,325 | `it3120-q-tt242-002` | Unlabeled black-outlined rounded-rectangle shape on pure white; RGB, 0 PNG text chunks; unclipped, not broken; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 8 | `public/figures/it3120/it3120-fig-m35-p03-01.png` | `it3120-mat-035` | p.3 | `462×93` | 16,433 | `it3120-q-tt242-003` | UML use-case `"Do A" --<<include>>--> "Do B"` on pure white (`border=255`, `far_min=255`); 0 PNG text chunks; tight unclipped crop; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 9 | `public/figures/it3120/it3120-fig-m35-p03-02.png` | `it3120-mat-035` | p.3 | `475×92` | 12,973 | `it3120-q-tt242-003` | UML use-case `"Do A" ---> "Do B"` solid arrow on pure white (`border=255`, `far_min=255`); 0 PNG text chunks; tight unclipped crop; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 10 | `public/figures/it3120/it3120-fig-m35-p03-03.png` | `it3120-mat-035` | p.3 | `475×94` | 17,443 | `it3120-q-tt242-003` | UML use-case `"Do A" <--<<include>>-- "Do B"` on pure white (`border=255`, `far_min=255`); 0 PNG text chunks; tight unclipped crop; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 11 | `public/figures/it3120/it3120-fig-m35-p03-04.png` | `it3120-mat-035` | p.3 | `462×94` | 16,616 | `it3120-q-tt242-003` | UML use-case `"Do A" --<<extend>>--> "Do B"` on pure white (`border=255`, `far_min=255`); 0 PNG text chunks; tight unclipped crop; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 12 | `public/figures/it3120/it3120-fig-m35-p04-01.png` | `it3120-mat-035` | p.4 | `254×212` | 12,232 | *(unreferenced)* | UML class box `"Đơn hàng"` with generic attributes (`- Mã số`, `+ Người tạo`, `# Khách hàng`, `/ Tổng tiền`) on pure white (`border=255`, `far_min=255`); 0 PNG text chunks; unclipped; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 13 | `public/figures/it3120/it3120-fig-m35-p05-s01.png` | `it3120-mat-035` | p.5 | `343×69` | 1,292 | *(unreferenced)* | UML composition connector (solid line + filled black diamond right) on pure white (`border=255`, `far_min=255`); mildly pixelated glyph, unclipped; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 14 | `public/figures/it3120/it3120-fig-m35-p05-s02.png` | `it3120-mat-035` | p.5 | `343×69` | 1,274 | *(unreferenced)* | UML aggregation connector (solid line + hollow diamond right); RGB, no alpha, 0 PNG text chunks; 6px white margin, AA stroke pixels only; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 15 | `public/figures/it3120/it3120-fig-m35-p05-s03.png` | `it3120-mat-035` | p.5 | `332×71` | 1,095 | *(unreferenced)* | UML generalization arrow (solid line + hollow triangle right); RGB, no alpha, 0 PNG text chunks; 6px white margin, AA stroke pixels only; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 16 | `public/figures/it3120/it3120-fig-m35-p05-s04.png` | `it3120-mat-035` | p.5 | `332×71` | 1,512 | *(unreferenced)* | UML realization arrow (dashed line + hollow triangle right); RGB, no alpha, 0 PNG text chunks; 6px white margin, AA stroke pixels only; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 17 | `public/figures/it3120/it3120-fig-m35-p06-01.png` | `it3120-mat-035` | p.6 | `585×101` | 14,290 | `it3120-q-tt242-004` | UML diagram `"Đơn hàng" <>-- "Mục hàng"` (hollow diamond left, `0..*` / `1`); RGB, no alpha, 0 PNG text chunks; 5–6px white margin, 0 isolated faint pixels `>3px` from stroke; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 18 | `public/figures/it3120/it3120-fig-m35-p06-02.png` | `it3120-mat-035` | p.6 | `586×101` | 13,919 | `it3120-q-tt242-004` | UML diagram `"Đơn hàng" ◆-- "Mục hàng"` (filled diamond left, `1` / `0..*`); RGB, no alpha, 0 PNG text chunks; 6px white margin, 0 isolated faint pixels `>3px` from stroke; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 19 | `public/figures/it3120/it3120-fig-m35-p06-03.png` | `it3120-mat-035` | p.6 | `584×93` | 12,431 | `it3120-q-tt242-004` | UML diagram `"Đơn hàng" --<> "Mục hàng"` (hollow diamond right, no multiplicity); RGB, no alpha, 0 PNG text chunks; 6px white margin, 0 isolated faint pixels `>3px` from stroke; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 20 | `public/figures/it3120/it3120-fig-m35-p06-04.png` | `it3120-mat-035` | p.6 | `582×93` | 11,938 | `it3120-q-tt242-004` | UML diagram `"Đơn hàng" --◆ "Mục hàng"` (filled diamond right, no multiplicity); RGB, no alpha, 0 PNG text chunks; 4–6px white margin, 0 isolated faint pixels `>3px` from stroke; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 21 | `public/figures/it3120/it3120-fig-m35-p08-01.png` | `it3120-mat-035` | p.8 | `326×213` | 16,607 | `it3120-q-tt242-005` | UML diagram `"Khách hàng"` with hollow diamonds to `"Cá nhân"` and `"Tổ chức"` on pure white; RGB, 0 PNG text chunks; 0 isolated faint watermark pixels; unclipped; no PII/SEB chrome. | **`VISUAL_CLEAN`** |
| 22 | `public/figures/it3120/it3120-fig-m35-p08-02.png` | `it3120-mat-035` | p.8 | `326×214` | 16,075 | `it3120-q-tt242-005` | UML diagram `"Khách hàng"` with hollow triangles from `"Cá nhân"` and `"Tổ chức"` on pure white; RGB, 0 PNG text chunks; 0 isolated faint watermark pixels; unclipped; no PII/SEB chrome. | **`VISUAL_CLEAN`** |
| 23 | `public/figures/it3120/it3120-fig-m35-p10-s01.png` | `it3120-mat-035` | p.10 | `342×80` | 970 | `it3120-q-tt242-006` | Low-res upscaled 1-to-1 relationship symbol (`"||—||"`) on pure white; RGB, 0 PNG text chunks; 0 isolated faint pixels; unclipped; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 24 | `public/figures/it3120/it3120-fig-m35-p10-s02.png` | `it3120-mat-035` | p.10 | `342×100` | 2,557 | `it3120-q-tt242-006` | Low-res upscaled UML generalization arrow (`"—▷"`) on pure white (slight line tilt, `>=252` AA halo only); RGB, 0 PNG text chunks; unclipped; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 25 | `public/figures/it3120/it3120-fig-m35-p10-s03.png` | `it3120-mat-035` | p.10 | `372×93` | 2,585 | `it3120-q-tt242-006` | Low-res upscaled UML aggregation arrow (`"—◇"`) on pure white (minor AA halo `dist<=5`); RGB, 0 PNG text chunks; unclipped; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |
| 26 | `public/figures/it3120/it3120-fig-m35-p10-s04.png` | `it3120-mat-035` | p.10 | `320×21` | 292 | `it3120-q-tt242-006` | Low-res upscaled solid horizontal UML association line (`"———"`) centered inside pure white strip (valid option icon pairing with `s01–s03`; **not** blank/broken/clipped); RGB, 0 PNG text chunks; no PII/SEB watermark/chrome. | **`VISUAL_CLEAN`** |

### 2.3 Bonus Visual Spot-Checks (`3 / 3 VISUAL_CLEAN`)

| # | Filename | `materialId` | Page | Dimensions | Active Pack Refs | Visual Observation | Verdict |
| ---: | --- | --- | :---: | :---: | --- | --- | :---: |
| B1 | `public/figures/it3180/v11-seb-m72-p28-cls-abcde.png` | `it3180-mat-072` *(HOLD_PRIVACY, PII only p.1 & p.31)* | p.28 | `290×252` | `it3180-q-m72v11-020` *(hold-only Q)* | Clean UML class diagram (`E 1–2 {abstract} B`, `D 1–* C`, `C/A —▷ B`) inside thin 1px gray rounded diagram card border; RGB, 0 PNG text chunks; no SEB/Quilgo/LMS/StuDocu chrome, no watermark, no PII. | **`VISUAL_CLEAN`** |
| B2 | `public/figures/it3190/it3190-fig-ck212-p06-01.png` | `it3190-mat-016` *(NMR, StuDocu)* | p.6 | *(213,781 B)* | *(unreferenced)* | Cropped 3-NN Moodle question card (training table `(x1, x2, Class)` + 3 options `a/b/c`, blue card tint, one selected radio button); zero StuDocu watermark/footer, zero URL bar, zero student name/email/MSSV. Candidate for optional unreferenced-PNG pruning. | **`VISUAL_CLEAN`** |
| B3 | `public/figures/it3190/it3190-fig-ck212-p07-01.png` | `it3190-mat-016` *(NMR, StuDocu)* | p.7 | *(210,797 B)* | *(unreferenced)* | Cropped 7-NN Moodle question card (same training table + 3 options `a/b/c`, blue card tint, one selected radio button); zero StuDocu watermark/footer, zero URL bar, zero student name/email/MSSV. Candidate for optional unreferenced-PNG pruning. | **`VISUAL_CLEAN`** |

---

## 3. Count Reconciliation & `HOLD_PRIVACY` Figure Coverage (`500` PNGs total, `26.70 MiB`)

- **Total disk PNGs:** `500` (`26.70 MiB`) = **`326`** actively referenced (`14.18 MiB`) + **`174`** unreferenced (`12.52 MiB`).
- **Breakdown by source `materialId` `publicationStatus / piiStatus` (via `figureRef.sourceRef`, fallback filename regex):**
  - `PENDING_OWNER_REVIEW / CLEAN`: `210` PNGs (`130` referenced, `80` unreferenced)
  - `PENDING_OWNER_REVIEW / NEEDS_MANUAL_REVIEW`: **`197`** PNGs (`159` referenced, `38` unreferenced) — reconciles cleanly with `185` reported by strict `-m##-` filename match in `PUBLICATION-PRIVACY-AUDIT-V11.md` §2.2: `185 + 9` (`it3190-fig-ck211/212/221/222-*`) `+ 2` (`v11-sv-f71-006/009`) `+ 1` (`it3120-fig-m35-p23-01.png`, whose `figureRef.sourceRef` maps to `it3120-mat-036` p.4) = **`197`**.
  - `HOLD_PRIVACY / REDACTION_REQUIRED`: **`93`** PNGs by `sourceRef.materialId` (`37` referenced, `56` unreferenced) — **`94`** by filename prefix when including `it3120-fig-m35-p23-01.png` (p.23 is unflagged in `it3120-mat-035`). Confirmed **`0`** PNGs cropped from `it3180-mat-072` flagged pages **p.1** or **p.31** (extracted pages span `9, 11–13, 15, 17, 19–21, 23, 25–29, 32–61`), `0` from `it3190-mat-019` p.1–8 (only p.10), `0` from `it3190-mat-020` p.1 (only p.11).

---

## 4. `NEEDS_MANUAL_REVIEW` (`197` PNGs across `17` PDFs) Border & URL-Overlap Provenance Check

Fast PyMuPDF inspection (`page.get_text("blocks")`, `page.get_links()`, and `page.get_image_rects()`) verified whether any PDF text-layer LMS/MOOC URL or StuDocu downloader footer/watermark token (hostnames + query session/attempt/cmid parameters) spatially intersected embedded PDF images, and compared exported PNG pixel sizes against embedded PDF image XObjects *(noting Apple Vision OCR was intentionally **not** run concurrently to respect the M1 Pro single-process OCR throttle while `exam-viewer` executed Wave P2.2–P2.3)*:

| `materialId` | PNGs (ref / unref) | `piiFlagTypes` | Pages w/ URL or StuDocu text | Text-URL bbox overlap on PNG pages | URI-link bbox overlap on PNG pages | Raw XObject / trim | Sub-crop / render | Risk Assessment |
| --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `it3120-mat-020` | 8 (`8/0`) | `unocrd_image_pages` | 0 | 0 | 0 | 0 | 8 | Low — manual UML sub-crops (`v11-ext-m20-*`); verified clean during Swarm B independent review; check p-level OCR output from P2.2. |
| `it3120-mat-023` | 7 (`7/0`) | `unocrd_image_pages`, `internal_mooc_url` | 18/21 | 0 | 0 | 2 | 5 | Low — 0 rect overlap between MOOC footer text and page images. |
| `it3120-mat-026` | 69 (`55/14`) | `lms_url_with_attempt_or_token` | 53/53 | **7*** | 0 | 15 exact (+54 trimmed XObj) | 0 | **Verified safe (*see note below)** — all 9 PNGs on the 7 overlap pages (`p15-01`, `p17-01`, `p31-01/02`, `p33-01`, `p35-01`, `p48-01/02`, `p50-01`) are **trimmed raw PDF image XObjects** (Chrome text footer not baked into bitmap) AND **all 9 are unreferenced (`refs=[]`)**. |
| `it3120-mat-027` | 11 (`6/5`) | `lms_url_with_attempt_or_token` | 11/11 | 0 | 0 | 6 | 5 | Low — 0 rect overlap. |
| `it3120-mat-036` | 21† (`14/7`) | `lms_url_with_attempt_or_token` | 23/23 | 0 | 0 | 13 | 10 | Low — 0 rect overlap. |
| `it3120-mat-037` | 4 (`3/1`) | `lms_url_with_attempt_or_token` | 8/8 | 0 | 0 | 0 | 1 | Low — 0 rect overlap. |
| `it3180-mat-060` | 1 (`1/0`) | `lms_url_with_attempt_or_token` | 12/12 | 0 | 0 | 1 | 0 | None — exact raw XObject, 0 overlap. |
| `it3180-mat-061` | 5 (`3/2`) | `unocrd_image_pages`, `lms_url_with_attempt_or_token` | 194/254 | 0 | 1 | 5 | 0 | None — 5/5 exact raw XObjects; PDF URI annotation does not render into bitmap. |
| `it3180-mat-062` | 7 (`7/0`) | `unocrd_image_pages` | 0 | 0 | 0 | 0 | 7 | Low — clean UML sub-crops (`v11-seb-m62-*`); check P2.2 image-page OCR summary. |
| `it3180-mat-063` | 5 (`5/0`) | `lms_url_with_attempt_or_token` | 20/20 | 0 | 0 | 3 (+1 1400px downscale) | 0 | None — raw XObjects only, 0 overlap. |
| `it3180-mat-064` | 40 (`37/3`) | `unocrd_image_pages`, `lms_url_with_attempt_or_token` | 253/275 | 0 | 9 | 36 (+4 1400px downscales) | 0 | None — 40/40 raw XObjects (4 proportionally scaled to 1400px max side); PDF URI annotations do not render into bitmaps. |
| `it3180-mat-067` | 8† (`8/0`) | `internal_mooc_courseware_url` | 19/19 | 0 | 0 | 9 | 0 | None — raw XObjects only, 0 overlap. |
| `it3180-mat-071` | 2 (`2/0`) | `lms_url_with_attempt_or_token` | 0 | 0 | 0 | 2 | 0 | None — raw XObjects only, 0 overlap. |
| `it3190-mat-015` | 3 (`1/2`) | `unocrd_image_pages` | 0 | 0 | 0 | 0 | 2 | Low — `0` URL/StuDocu text; `1` referenced (`it3190-fig-ck211-*`). |
| `it3190-mat-016` | 2 (`0/2`) | `unocrd_image_pages`, `studocu_footer`, `studocu_watermark` | 13/13 | 0 | 0 | 0 | 2 | **Verified `VISUAL_CLEAN`** (B2 & B3 above) and both unreferenced (`refs=[]`). |
| `it3190-mat-017` | 2 (`0/2`) | `unocrd_image_pages` | 0 | 0 | 0 | 1 | 1 | Low — both unreferenced (`refs=[]`). |
| `it3190-mat-018` | 2 (`2/0`) | `unocrd_image_pages` | 0 | 0 | 0 | 2 | 0 | None — raw XObjects only, 0 overlap. |

*\*`it3120-mat-026` overlap detail:* On 7 pages (`p.15, 17, 31, 33, 35, 48, 50`, page height `792 pt`), an embedded diagram extended past the bottom margin (`y0=764..y1=881..1028`), causing Chrome's separate text-layer footer rectangle (`y=768..777`) to intersect the PDF placement rect. All 9 exported PNGs (`m26-p15-01` `930×731` vs raw `938×734`, `m26-p17-01` `1187×650` vs `1194×651`, `m26-p31-01/02`, `m26-p33-01` `1215×466` vs `1222×473`, `m26-p35-01` `1129×473` vs `1162×480`, `m26-p48-01/02`, `m26-p50-01` `752×370` vs `766×374`) preserve the full overflow height as trimmed raw PDF image XObjects — confirming the PDF text footer is **not** embedded in the pixels — and **none of the 9 files is referenced** anywhere in `public/packs/`.  
*†Small `±1–2` variance between `sourceRef`-grouped total (`it3120-mat-036`: 21, `it3180-mat-067`: 8) and filename-prefix raw count (`23`, `9`) comes from cross-reused figures (`it3120-fig-m35-p23-01.png` referencing `mat-036`, and `v11-*` naming).*

### Recommendation
- **No recropping or image redaction is required for any of the `26` flagged-page PNGs (`26/26 VISUAL_CLEAN`).**
- **Optional hygiene improvement (post-approval):** Consider excluding the **`174` unreferenced disk PNGs** (`12.52 MiB`, including `56` unreferenced `HOLD_PRIVACY` crops, the `9` unreferenced `it3120-mat-026` overflow diagrams, and the `2` unreferenced `it3190-mat-016` Moodle cards B2–B3) from production deployment in a future cleanup pass to reduce static bundle footprint while leaving all `326` active figures untouched.
