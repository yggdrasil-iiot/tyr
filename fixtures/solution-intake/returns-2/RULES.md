# Returned xlsx comparison sheet (P4-F B3b)

A third format of `PUT /api/interpretations-return` (`../returns-1/RULES.md`): `"format": "xlsx"`. It is the same
projection of the same model as the HTML definition document, laid out as a workbook, so its expectations are the
independently written HTML tables of `../returns-1/oracle.json`: no new oracle is written for this format.

## 1. Reply

As for the other formats, except that the file is binary: the reply carries `contentBase64` (the file's bytes in
base64) instead of `content`; `sha256` is the SHA-256 of those bytes; `mediaType`
`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`; `fileName` ends in `.xlsx`. Request checks and
refusals are those of `../returns-1/RULES.md` section 1, with `xlsx` a third accepted format.

## 2. Workbook

- Sheets, in this order: `info`, then one sheet per HTML section, named by the section id (`pins`, `summary`,
  `endpoints`, `generation`, `claims`, `references`, `issues`, `unresolved`, `assessments`, `decisions`).
- `info` has the header row `항목`, `값` and these rows: `문서` / `설정 기반 데이터 정의서 대조표`; `상태` / the HTML
  document's statement that it is a review record and not a Bifrost approval, and that undecided and unresolved items
  are not confirmed values; `snapshot` / `<id> @ <version>`; `snapshot digest` / the digest; `sidecar revision` / the
  revision; `JSON 보고서 sha256` / the same hex value the HTML document names.
- Every other sheet: row 1 holds the HTML table's header cells in order; the following rows hold the HTML table's
  body rows, cell for cell, with the same texts (so `-` for an absent value). A section without rows has only the
  header row.
- Every cell is an inline string (`t="inlineStr"`), including numbers, so nothing is computed and nothing that starts
  with `=`, `+`, `-` or `@` is read as a formula. No formula, shared string table, macro, external link, defined name
  or relationship outside the package. Characters not allowed in XML 1.0 are replaced by U+FFFD.
- The package is deterministic: the same state gives the same bytes (fixed part order and timestamps).
