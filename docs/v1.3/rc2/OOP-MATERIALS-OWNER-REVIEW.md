# IT3100 (OOP) Non-Public Materials — Product Owner Review & Decision Table (RC2)

- **Generated (UTC):** `2026-12-09T21:45:00Z`
- **Scope:** The **19 non-public IT3100 files** out of `56` total (`37` canonical HUST IT3100 files are already verified zero-PII, `<= 20 MiB`, and staged as `APPROVED_PUBLIC`).
- **Policy Guardrail (RC2 R2.3):** Zero commercial-platform (`Studocu`, `Scribd`), third-party watermarked (`TailieuVNU.com`), external-university, off-syllabus C++, or exam-room desk-photo files were auto-approved. **No copyright watermarks or attributions were stripped.**

---

## 1. Quick Decision Summary (`19` Non-Public Files)

| Bucket | Count | Material IDs | Recommended PO Action | Impact on App Functionality |
| --- | ---: | --- | --- | --- |
| **`PENDING_OWNER_REVIEW`** *(Explicit Decision Needed)* | **2** | `m024`, `m044` | Confirm **`LOCAL_ONLY`** for both | **Zero impact** on HUST curriculum (`m024` has 0 refs; `m044` extracted supplementary practice Qs still work cleanly) |
| **`HOLD_PRIVACY`** *(Commercial Platform + PII / Watermarks)* | **8** | `m014`, `m015`, `m050`, `m051`, `m053`, `m054`, `m055`, `m056` | Confirm **`LOCAL_ONLY`** for all 8 (especially external/watermarked `m050–056`) | **Zero impact** on HUST exams/lessons (`m014/015` have 0 refs; external supplementary practice Qs still work cleanly) |
| **`LOCAL_ONLY`** *(Permanently Excluded)* | **8** | `m013`, `m025`, `m037`, `m038`, `m039`, `m040`, `m041`, `m052` | No action needed — keep permanently excluded | **Zero impact** (`0` pack refs; clean canonicals `m023, m027, m033, m036` are already `APPROVED_PUBLIC`) |
| **`DUPLICATE_ALIAS`** *(Resolved Automatically)* | **1** | `m028` → `m029` | No action needed | UI automatically opens sanitized `it3100-mat-029` |

---

## 2. Explicit Product Owner Decision Queue (`10` Files: `2 PENDING_OWNER_REVIEW` + `8 HOLD_PRIVACY`)

| ID | Current Status | Institution / Origin | Size / Pages | Pack Refs | Exact Privacy & Rights Risk | Recommended Disposition | PO Decision |
| --- | --- | --- | :---: | :---: | --- | --- | :---: |
| `it3100-mat-024` | `PENDING_OWNER_REVIEW` | HUST (`cuối kì 20222-đã nén.pdf`) | 14.28 MiB / 117p | `0` | 117 raw exam-room camera photos of monitors; visual audit of p.63/67/83 confirmed internal MOOC URL bars (`activate_block_id=...`) AND printed exam attendance/ID sheets (`MSSV`/`Mã HP`) visible beneath keyboards. Questions are already cleanly covered via `m035`. | **`LOCAL_ONLY`** *(keep offline)* | [ ] Keep `LOCAL_ONLY` / [ ] Authorize manual 117-page pixel audit |
| `it3100-mat-044` | `PENDING_OWNER_REVIEW` | `EXTERNAL_PTIT` (`INT1332`, **Scribd** ID `932205579`) | 0.05 MiB / 21p | 100 supp Qs / 1 supp exam | External university (PTIT) document downloaded from commercial platform Scribd + PDF `Author` metadata; third-party redistribution rights unverified. | **`LOCAL_ONLY`** *(keep supplementary Qs only, do not host raw Scribd PDF)* | [ ] Keep `LOCAL_ONLY` / [ ] Confirm rights & scrub metadata |
| `it3100-mat-014` | `HOLD_PRIVACY` | HUST (`DeGiuaKyOOP20231_rumor.pdf`, **Studocu**) | 0.18 MiB / 11p | `0` | Commercial Studocu wrapper + `lOMoARcPSD` watermark + personal downloader email on all 11 pages + author metadata; unverified Studocu ToS redistribution rights; 0 pack refs. | **`LOCAL_ONLY`** *(0 pack refs; avoid Studocu ToS exposure)* | [ ] Keep `LOCAL_ONLY` / [ ] Explicit PO Studocu waiver + redact |
| `it3100-mat-015` | `HOLD_PRIVACY` | HUST (`LiThuyetTongHop1.pdf`, **Studocu**) | 1.72 MiB / 30p | `0` | Commercial Studocu wrapper + personal downloader email on all 30 pages + 8-digit student MSSV in PDF `Author` metadata + third-party web links; 0 pack refs. | **`LOCAL_ONLY`** *(0 pack refs; official HUST slides `m001–m012` already public)* | [ ] Keep `LOCAL_ONLY` / [ ] Explicit PO Studocu waiver + redact |
| `it3100-mat-050` | `HOLD_PRIVACY` | `EXTERNAL_HCMUT` (`TNo_ĐềCuongBKHCM.pdf`, **Studocu**) | 4.63 MiB / 60p | 19 supp Qs / 1 supp exam | External university (HCMUT) + commercial Studocu wrapper + downloader email on all 60 pages (text + OCR). | **`LOCAL_ONLY`** *(external university + Studocu)* | [ ] Keep `LOCAL_ONLY` |
| `it3100-mat-051` | `HOLD_PRIVACY` | `EXTERNAL_TDTU` (`TNoOOP1.pdf`, **Studocu**) | 0.35 MiB / 13p | 32 supp Qs / 1 supp exam | External university (TDTU) + commercial Studocu wrapper + downloader email on all 13 pages. | **`LOCAL_ONLY`** *(external university + Studocu)* | [ ] Keep `LOCAL_ONLY` |
| `it3100-mat-053` | `HOLD_PRIVACY` | `EXTERNAL_UET_VNU` (`ĐềThiUET1.pdf`, **TailieuVNU + Studocu**) | 0.82 MiB / 4p | 13 supp Qs / 1 supp exam | External university (UET-VNU) + **`TailieuVNU.com` copyright watermark** + commercial Studocu downloader emails on all 4 pages. **Cannot strip third-party watermarks.** | **`LOCAL_ONLY`** *(permanently do not host)* | [ ] Keep `LOCAL_ONLY` |
| `it3100-mat-054` | `HOLD_PRIVACY` | `EXTERNAL_UET_VNU` (`ĐềThiUET2.pdf`, **TailieuVNU + Studocu**) | 1.25 MiB / 4p | 11 supp Qs / 1 supp exam | External university (UET-VNU) + **`TailieuVNU.com` copyright watermark** + Studocu downloader emails + `/T` annotation titles. | **`LOCAL_ONLY`** *(permanently do not host)* | [ ] Keep `LOCAL_ONLY` |
| `it3100-mat-055` | `HOLD_PRIVACY` | `EXTERNAL_UET_VNU` (`ĐềThiUET3.pdf`, **TailieuVNU + Studocu**) | 1.22 MiB / 3p | 20 supp Qs / 1 supp exam | External university (UET-VNU) + **`TailieuVNU.com` copyright watermark** + Studocu downloader emails + **61 MuPDF xref format errors**. | **`LOCAL_ONLY`** *(permanently do not host)* | [ ] Keep `LOCAL_ONLY` |
| `it3100-mat-056` | `HOLD_PRIVACY` | `EXTERNAL_UET_VNU` (`ĐềThiUET4.pdf`, **TailieuVNU + Studocu**) | 0.73 MiB / 4p | 8 supp Qs | External university (UET-VNU) + **`TailieuVNU.com` copyright watermark** + Studocu downloader emails + author metadata. | **`LOCAL_ONLY`** *(permanently do not host)* | [ ] Keep `LOCAL_ONLY` |

---

## 3. Permanently Excluded Duplicates & Off-Syllabus Files (`8 LOCAL_ONLY` + `1 DUPLICATE_ALIAS`)

| ID | Final Status | Size | Reason for Permanent Exclusion | Canonical Replacement (Public) |
| --- | --- | ---: | --- | --- |
| `it3100-mat-028` | `DUPLICATE_ALIAS` | 0.29 MiB | Exact byte-for-byte SHA-256 duplicate of `m029` (also had metadata MSSV) | `it3100-mat-029` (`APPROVED_PUBLIC`, sanitized) |
| `it3100-mat-013` | `LOCAL_ONLY` | 0.46 MiB | Studocu PII wrapper near-duplicate of 20221 MOOC exam (`0` pack refs) | `it3100-mat-023` (`APPROVED_PUBLIC`, sanitized) |
| `it3100-mat-039` | `LOCAL_ONLY` | 2.88 MiB | Studocu scanned PII wrapper near-duplicate of 20221 MOOC exam (`0` pack refs) | `it3100-mat-023` (`APPROVED_PUBLIC`, sanitized) |
| `it3100-mat-040` | `LOCAL_ONLY` | 0.24 MiB | Studocu PII wrapper exact-content duplicate of 20202 sample (`0` pack refs) | `it3100-mat-036` (`APPROVED_PUBLIC`, sanitized) |
| `it3100-mat-041` | `LOCAL_ONLY` | 4.67 MiB | Studocu PII wrapper near-duplicate of 20232 MOOC analysis (`0` pack refs) | `it3100-mat-027` (`APPROVED_PUBLIC`, sanitized) |
| `it3100-mat-037` | `LOCAL_ONLY` | 1.05 MiB | Re-encoded scan near-duplicate of 20232 midterm + lecturer name in filename (`0` pack refs) | `it3100-mat-033` (`APPROVED_PUBLIC`, `raw_clean`) |
| `it3100-mat-025` | `LOCAL_ONLY` | 13.52 MiB | Raw un-OCR'd 117p camera scan duplicate of `m024` (`0` pack refs) | Held (`m024` / questions in `m035`) |
| `it3100-mat-038` | `LOCAL_ONLY` | **53.69 MiB** | Oversized `> 25 MiB` bloated Print-to-PDF duplicate of `m024` (`0` pack refs) | Held (`m024` / questions in `m035`) |
| `it3100-mat-052` | `LOCAL_ONLY` | 2.72 MiB | **Excluded per RC2 R2.3:** UIT VNU-HCM off-syllabus **C++** material + Studocu emails + student full name & 8-digit UIT MSSV on p.2 cover (`0` pack refs) | None (off-syllabus C++) |
