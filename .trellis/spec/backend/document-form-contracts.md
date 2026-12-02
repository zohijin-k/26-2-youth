# Document OCR and Form Contracts

## Accepted alternatives at final review

The published slot's `accepted_doc_types` applies to upload and final review.
The engine's single-type `RequiredDocumentSpec` must select an allowed observed
type from that exact slot, preserving required/date/signature/slot constraints.
Do not rewrite `Document.doc_type` or borrow another slot's alternative to fill
missing evidence. A transcript in `certificate_1_exam` is allowed; an interview
document there is not. Low trust stays REVIEW, and an independently established
old issue date stays FAIL. `test_accepted_types_final_review.py` covers these
boundaries. Original OCR/model/receipt policies are unchanged.

## 1. Scope and trigger

Use this contract when changing OCR/text ingestion, resident-number redaction, NHIS acquisition-loss/qualification/payment, insurance portal, NTS business-proof or resident-history readers and their demo verdict adapters. Form selection uses body text and coordinates. Preserve the existing government24 and generic qualification entry points.

## 2. Signatures

- `nhis_common.birth_from_rrn(text: str) -> date | None` preserves the established century mapping and legacy search behavior. New form value cells must separately full-match the allowed RRN shape.
- `extract(pages, today=None)` returns `detected_type`, `type_confidence`, `fields`, `validations`, `warnings`, and form metadata.
- New form metadata: `form_kind`, `structure_complete: bool | None`; `None` retains legacy validation behavior. A/B document numbers remain internal attributes, not extracted fields.
- `check_document(req, ocr, declared_issue_date=None, file_format="pdf", identity=None, related_nhis_docs=None, suggested_slot_label=None)` keeps its public signature. Its wrapper formats guidance after all rule paths, including early returns.
- `DocType.NHIS_QUALIFICATION` is registered in `engine_v2.engine.EXTRACTORS`. No DB migration or new environment setting is required.
- `privacy.mask_rrn(text: str) -> str`, `mask_markup_rrn(text: str) -> str`, `mask_data(value: Any) -> Any` and `mask_words(words)` are the shared text, markup, nested-data and coordinate-batch redaction boundaries.
- `format_text.normalize_numeric_text(text: str) -> tuple[str | None, tuple[str, ...]]` returns normalized integer text and correction categories. Empty input returns an empty string. Unreadable input returns `None`.
- `nhis_payment.PaymentResult` carries optional `form_kind` and `structure_complete` metadata. The government eight-column family enters through `nhis_payment.extract` and `nhis_payment_gov.recognizes`.
- `nhis_payment.has_failed_payment_validation(fields) -> bool` recognizes critical identity/type/month/numeric/arithmetic failures in serialized `판독검증실패`. Fresh conversion, monetary facts and engine conversion share it, including historical markerless rows with cached PASS.
- `business_registration.extract(pages, today=None)` is registered under `DocType.BIZ_REG_PROOF`. `ensure_business_required_fields(result)` and `ensure_nhis_required_fields(result)` retain required-field checks after common field filtering.

## 3. Data contracts

- Demo `OcrResult.fields` contains string values. `성명`, `생년월일`, `발급일` are required for the new forms; dates use ISO format.
- `양식판독상태` is `완전` or `불완전` for new form results. Failed structure caps confidence at 0.4 and remains visible in `판독검증실패`.
- Final header-value removal cannot leave acquisition-loss or notification missing required fields with all checks passed. Run `ensure_nhis_required_fields` after conversion and after the unchanged common safety filter.
- Qualification `가구원목록` is JSON with Korean keys `성명`, `생년월일`, `자격취득일`, `자격상실일`. Emit it and `가구원수` only for a complete structure. Partial members must not become an authoritative reduced household count.
- Emit `자격확인요청일` separately; it is never an issue-date source. Notification number and validity date stay internal, and validity adds no eligibility rule. Do not infer `가입구분` from subscriber-role labels.
- Insurance row output preserves existing names and fields. Acquisition and parenthesized receipt dates are separate occurrences even when their values are equal. Erase resident-number source tokens even when header identity is ambiguous.
- Payment `월별납부내역` is a JSON list with twelve printed months and eight amount cells per row. Empty optional cells serialize as JSON null. Existing `billed_by_month`, `paid_by_month`, `건강보험료` and average aliases retain their existing meanings. `숫자형식교정` records corrected row, column and categories. The dedicated government reader emits no unprinted insurance category.
- Business proof requires `발급번호`, `과세유형`, `상호`, `사업자등록번호`, `성명`, `생년월일`, `사업장소재지`, `개업일`, `사업자등록일`, `업태`, `종목`, `공동사업자유무` and `발급일`. `업태` and `종목` serialize nonempty string lists as JSON. `공동사업자유무` is `있음` or `없음`. Internal address/list values stay within existing response allowlists.
- Explicit payment review/failure, supplied subthreshold or invalid confidence, and present incomplete structure prevent monetary fields from establishing income facts. Preserve stored fields for officer inspection. Engine conversion carries a high-confidence explicit `NEEDS_REVIEW` through the existing OCR threshold without changing the stored confidence.
- Historical payment rows retaining a critical failed validation require the same read-time monetary suppression and review confidence even when cached status is PASS. Retain the stored row for owner-controlled cleanup.

## 4. Validation and error matrix

| Evidence | Result |
|---|---|
| Recognized complete new form | Continue existing business and identity rules |
| Unknown/conflicting form, missing required value, malformed cells | Failed checks, confidence at most 0.4, `NEEDS_REVIEW` |
| New A/B/C has two physical pages or wrong page marker | Incomplete structure; `NEEDS_REVIEW` |
| Acquisition identity missing or mismatching | `NEEDS_REVIEW`; another person's history must not establish `FAIL` |
| Qualification applicant is a household member | Existing subscriber assessment still requires the matching payment/qualification pair |
| Correct document in the wrong slot | Existing `WRONG_DOCUMENT_TYPE` behavior; qualification/acquisition are not substitutes |
| Issue date equals announcement date | Accepted by the unchanged inclusive lower bound |
| PDF finding with photo retake guidance | Remove only `PHOTO_RETAKE_GUIDANCE`; retain all other sentences and jpg/png output |
| Acquisition lower-row loss <= upper-row acquisition | Valid neighbor order, including a coverage gap |
| Acquisition lower-row loss > upper-row acquisition | Incomplete structure and `NEEDS_REVIEW` |
| Payment numeric correction with matching eight column sums and paid grand total | Retain correction record and continue normal checks |
| Payment unreadable amount, conflicting period, crossing metadata or mismatching arithmetic | Incomplete structure, confidence at most 0.4 and `NEEDS_REVIEW` |
| Business checksum failure, missing reference identity or missing/mismatching representative identity | `NEEDS_REVIEW` |
| Corporate/unknown business entity code or conflicting corporate text | Suppress representative birth and require identity review |
| Resident unassigned/duplicate ordinal or missing address-entry ordinal | Failed history validation, all field confidence at most 0.4 and `NEEDS_REVIEW` |

Structural review precedes eligibility rejection based on partial history. A strong title may establish document type while its form/fields remain incomplete. Preserve existing government24 multi-page behavior.

## 5. Good, base, and bad cases

- Good: one observed identity value row, a unique valid date between confirmation and issuer, correct table headers and marker, and complete row cells.
- Base: an existing generic qualification PDF stays on its prior PdfText reader; the existing family/subscriber helper is unchanged.
- Bad: a neighboring RRN header used as a name; two competing identity rows; malformed extra dates ignored after a valid date; a marker row hiding an extra member; missing headers replaced by default column guesses; management cells shortened by discarding unknown text.

## 6. Required tests

- Font/model independent coordinates: NHIS required identity, form structure, qualification rows, insurance portal cells and century mapping.
- Text-layer PDFs: use the existing cjk `TextWriter` helper and temporary storage. A model/font asset skip must not suppress coordinate coverage.
- `demo/backend/tests/test_portal_uploads.py`: actual TestClient uploads agree with direct reading under renamed nonfixture filenames and differing expectations; assert normal PASS, multi-page review, dedicated identity review and existing paired-member behavior.
- `test_document_guidance.py`: assert the exact photo fragment is the only output difference for PDF, including early returns.
- Run engine tests, backend pytest tests, P2 and the existing backend scenario modules. Compare failures against an explicit baseline; do not delete or weaken existing tests.
- Privacy suites must cover full/split and compact/spaced identifiers, all eight sex digits, date validation, merged ASCII labels, G+18 whole/split identifiers, markup entities/continuations, raw text, batch adapters and historical response projections. Actual temporary uploads must assert birth preservation and absence of the fictitious suffix in OCR JSON, findings, responses, logs and serialized objects.
- `test_p2_acquisition.py` and `test_p2_qualification.py` cover one-to-ten rows, two-to-four-character names, scaling/jitter/skew, optional empty columns, markers, missing/hidden cells and scoped date ambiguity. Keep the recent-five-year helper's established meaning when testing gaps.
- `test_p2_payment.py`, `test_p2_payment_uploads.py`, `test_p2_payment_facts.py` and review regressions cover twelve months/eight columns, optional nulls, all column totals, correction-plus-arithmetic, complete-cell metadata, final required guards and income-status propagation. Include legacy payment arithmetic failures through text-layer uploads.
- `test_business_registration.py` and `test_p2_business_uploads.py` cover all thirteen required fields, checksum, personal/corporate identity, multiline tails through the joint-section boundary, partial joint columns and competing issuer dates. Preserve registration-before-opening cases.
- `test_p2_resident.py` and `test_p2_resident_uploads.py` cover three-page history, source-shaped isolated note ordinals, arbitrary contiguous starting numbers, unnumbered annotations and unresolved-history confidence through core/demo verdicts.

## 7. Wrong versus correct

- Wrong: take the first name/date-like substring, ignore extra candidates, and trust successful-check counts after a field is removed.
- Correct: delimit the form's value cells, validate the entire value and candidate uniqueness, preserve failed checks after safety filtering, and connect missing/ambiguous evidence to review.
- Wrong: publish only the household rows that happened to parse or use default coordinates as proof that a table exists.
- Correct: require observed table structure and all required row evidence before publishing an authoritative list/count.

## 8. Coordinate layout evidence

- Spaced labels are comparison views only. Keep original value tokens/bounds; never merge single-character words into person or workplace values. New-form `nhis_forms.label_hits` checks glyph spacing without changing the legacy common reader.
- Identity values may start left of their centered header. Scope below the header, require horizontal overlap with that label and unique candidates, and stop before the next section. Side role labels and header-only values are not names.
- Derive ordered table boundaries from persistent gaps in body word intervals, including marker cells for empty optional columns. Headers identify/order columns; their start positions are not cell edges. Reject missing/ambiguous corridors. Reserve observed date tokens before measuring acquisition-history employer overprints, and preserve the employer continuation completeness check.
- Reconstruct label comparison order from normalized coordinate lines. `OcrResult.text` has pixel-sized reading-order buckets and can reorder separated glyphs after resolution changes or small vertical perturbations.
- Portal header/row regions use labels, header height, table end cues and row spacing. Portal numbers are 14 digits; government document-number validation remains separate. Receipt and acquisition dates remain distinct occurrences in the same row band.
- Resident-document coordinate classification is a fallback after legacy keywords fail. Require a large upper-page `주민등록표` title and adjacent title subtype, ignoring parenthesis damage. Side/lower notices and combined/contradictory subtype evidence cannot resolve a type. Preserve the resident field extractor and existing review behavior after classification.
- Cover both normalized geometry changes and resolution scaling, plus final adapter/verdict behavior. Coordinate evidence alone is not an end-to-end OCR accuracy claim.

## 9. Redaction lifecycle

Redact after the earliest complete textual context is acquired and before an adapter exposes or retains it. Own, Apple, EasyOCR and Paddle adapters sanitize complete word batches. `OcrResult.__post_init__` sanitizes generic coordinate results and split words. Text-layer `_load_pages` builds that result before extraction. PageImage text, PdfText raw reads, LocalOcr routing probes and external OCR text/HTML/OTSL results use the same recognizer. Raw `OcrWord` construction is transient because neighboring fragments can establish a preserved identifier.

A candidate has a date-valid front six digits and sex digit 1–8, with supported whitespace/dash separators. Retain those seven digits and replace the final six digits with stars, preserving text length and geometry. Century validation uses 2000 for sex digits 3/4/7/8 and 1900 otherwise. Digit boundaries and an explicit G+18-digit exclusion preserve other document identifiers. Complete batches must resolve G+13/five-digit and three-word splits before redaction. Geometry separates distant columns, and output preserves word order, coordinates and confidence.

OTSL continuation cells are sanitized after reconstruction. HTML matching spans inline markup/entities while retaining cell/block boundaries. `mask_data` covers newly persisted OCR/findings/review/score JSON and historical applicant/officer projections. Original upload and split-page bytes can retain printed identifiers. Existing artifacts and old database rows require separate owner-controlled cleanup.

```python
# Returned OCR batches have enough context for preserved split document IDs.
words = mask_words(recognized_words)
return OcrResult(engine=engine_name, words=words)

# Persisted or historical nested JSON receives a second shared boundary.
safe_payload = mask_data(payload)
```

## 10. Bounded OCR forms

- `nhis_forms.label_hits(..., x_bounds=...)` permits justified glyph labels only within observed label-cell bounds. Preserve source value tokens.
- `table_columns(..., optional_columns=(), minimum_gap_ratio=1.0)` keeps strict defaults. Supported OCR forms opt into observed header-backed optional columns and a half-glyph corridor where needed. Bound rows by the observed blank marker before discovering whitespace.
- Ignore artifacts only with scoped geometry/confidence evidence. Marker punctuation may vary. Ordinary names, dates, numbers and employer fragments beside/after a marker remain completeness evidence. Date-shaped invalid loss tokens retain their date-cell role even beside an oversized employer box.
- `confirmation_issue_date` requires a unique confirmation/organization block and a unique full date within it. Same-valued request/validity dates elsewhere are harmless. Extra valid/malformed date evidence overlapping the issuer invalidates uniqueness.
- Preserve the existing positive recent-five-year date paths and explicit-period precedence. Neighbor gaps alone add no coverage rule. Absent range evidence is not proof of insufficient coverage; use the tri-state contract below.

## 11. Payment and business cells

Payment numeric correction is restricted to bounded OCR amount cells. Allowed substitutions are O/o to 0, I/l to 1 and valid three-digit grouping punctuation. Unknown letters or malformed grouping remain unreadable. Text-layer values keep their grammar. Every column sum and the paid grand total must match before corrected values establish completeness.

Read metadata as complete observed cells. Account for crossing words and all pre-table period candidates, including periods grouped with the unit annotation. Document numbers require full-cell matching. An explicitly observed empty workplace is valid. A missing workplace cell or header-only purpose remains reviewable after final field safety filtering. Legacy required/numeric/continuity/arithmetic payment validation failures also cap confidence.

Business number validation reuses `job_common.brn_is_valid` and full-matches the printed number. Personal entity codes are 01–79 and 90–99. Corporate codes 81–88, unknown codes 80/89 and explicit corporate taxpayer text cannot establish a representative birthday. Compare both representative name and birth with reference identity before continuing normal assessment.

Multiline business values extend through the observed following section header. Account for crossing fragments at that boundary. Joint-participant columns use observed side-caption/value bounds, aligned row counts and row pitch. Partial names or identifiers require review even when another cell states absence. Read opening/registration/issue dates as metadata, preserving the supported registration-before-opening case.

## 12. Resident history evidence

Associate an isolated ordinal with a law-change annotation only when adjacency is unique under relative font height and observed row pitch. Account for observed ordinals across pages. Preserve established contiguous offsets and unnumbered annotation handling. A remaining history failure caps every extracted field and demo confidence at 0.4 and contributes a review warning. Declared-date and residence checks using those uncertain fields must remain reviewable.

## 13. Exact-shape reproduction and contextual labels

- Preserve every source word box, order, confidence, literal label and page size when reproducing a masked layout. Use obviously fictitious values and balanced arithmetic. A word-shape digest can protect the full projection without requiring access to source documents during tests. Masked prose cannot establish embedded label text. Obtain public label-only context before attributing an unreproduced failure to geometry.
- Payment group labels are scoped after metadata, before the first printed month and above observed component headings. Notice prose can legitimately repeat a group label. Reconstruct horizontal/vertical header fragments only in a comparison view, require all eight component columns in their printed order and retain body-corridor, required-cell, correction-record and arithmetic checks.
- NHIS issue-date selection uses a leading standalone organization/role anchor below confirmation. Later notice prose mentioning the organization is separate evidence. Date fragments may share the confirmation baseline or span lines. Require exactly one entire valid date sequence. Labeled output/request/validity dates cannot supply it. Extra malformed date-shaped words remain uncertainty, including alphabetic date lookalikes.
- Resident page markers can remain reliable after duplicate body history lowers the LocalOcr document confidence to 0.4. The paging exception requires reliable independent classification/marker evidence and solely history/occurred or derived page-completeness failures. External OCR, fallback reasons, unrelated failed fields and other low-confidence values retain review. Preserve history/residence uncertainty independently.

## 14. Acquisition-history coverage evidence

- `자격이력자료` retains `period` and `rows`, with `recent_five_years_covered: true | false | null`, `coverage_basis: query_period | full_history | history_rows | undetermined`, `coverage_years` and `period_label_present`. LocalOcr must preserve the extractor's null; a failed boolean validation does not replace it.
- A readable explicit query period determines coverage using the requested cutoff and issuance date. An observed unreadable/conflicting period label requires review even when rows extend beyond the cutoff. Row-based positive evidence retains the existing helper's behavior; insufficient row-only evidence is unknown.
- **Inference (추정):** a recognized NHIS form with no query-period label, a geometrically valid table-ending 이하여백 and every existing form/history check passing represents complete history. This supports recent coverage even when the earliest acquisition is newer than the cutoff. The supporting evidence is the absent period cell and explicit blank-table ending; it is not an independently verified issuer guarantee. Missing marker or incomplete structure never establishes this inference.
- `NHIS_HISTORY_PERIOD_UNREADABLE` is review-only. Structural failures retain the earlier `REQUIRED_FIELD_UNREADABLE` review gate. Only a sufficiently readable insufficient explicit period can produce `NHIS_HISTORY_PERIOD_MISSING` FAIL and reissuance guidance. Legacy negative/no-period results may retain the missing code for compatibility, but severity and guidance must be review/manual inspection.
- Markerless legacy JSON retains prior true booleans and positive date recalculation, including old empty-period representations. New evidence is recalculated for the actual requested year count where its basis is a period or rows. Missing/malformed/contradictory evidence must not become stricter than the prior result or establish an automatic rejection.
- Regression checks must cover complete recent history with one gap/current blank loss, missing/out-of-table/ambiguous markers, malformed structure, insufficient/readable and unreadable explicit periods, old positive text/image histories, old JSON and low-confidence short periods. Keep prior snapshot digests for pre-existing fields while separately asserting additive JSON keys.


## 12. Independent file quality

Resolution measurements are proxies, not proof that required information is absent. Since the user-approved December 2 youth safeguard, LOW_IMAGE_QUALITY and IMAGE_RESOLUTION_TOO_LOW remain NEEDS_REVIEW even with OCR nonrecognition. Raw measurements and the 0.6 threshold stay unchanged. Upload and final engine stage one must agree; independently confirmed type, identity, date, page and file violations remain FAIL. Savings policy is unchanged. See failure-filtering.md section 11 and its December 2 safeguard. No income, age or work threshold changes are authorized.


## Account attachment boundary

The applicant account section stores bankbook bytes through the existing document store and inline preview route. Validate content and size before persistence; retain `bankbookFileName` across delayed autosaves. An uploaded bankbook is `NEEDS_REVIEW` until an officer compares the printed account, and its review status participates in review aggregation without changing engine rules. Compare account holder against verified identity at final-check and submit. Historical filename-only fixtures retain compatibility; filenames alone are not document verification.


## Managed posting templates

New posting screens create `workflow_version=1`; extension data lives under `/workspace` while legacy response schemas remain stable. `ProgramForm` is an additive table, so existing databases start through `create_all` without a destructive reset. All automatic candidates, including AcroForm widgets, require explicit human review. Empty/image-only drafts require manual fields. Validate finite boxes against actual PDF page bounds, normalize absent choice groups, and keep renderer types compatible with existing coordinates. Saving a layout clears its confirmation hash. Publishing managed postings requires every form to have fields and a confirmation hash matching the current layout, existing PDFs and a valid period. Preserve original coordinate fixtures.


## Published program applications

Generic `posting_<id>` applications freeze confirmed layouts, selected document requirements and copied PDF bytes in an additive `ProgramApplicationSnapshot`. Keep built-in eligibility and engine rules unchanged. Applicant fields use globally unique public IDs and positive projections; validate field types and redact resident-number text before persistence. Name/birth autofill is server-locked. Generic application/form/file routes reuse the existing applicant cookie hash and require owner access; officer routes stay separate.

Generic review is PASS only when all submitted documents and required slots are PASS and required form fields are complete. Otherwise use NEEDS_REVIEW; confirmed document FAIL still blocks submission through shared document checks. Always show the unconfigured-eligibility notice to officers. Recheck current posting state/period before draft submission; keep submitted snapshots readable after later posting edits or closure. Do not connect an incompatible score sheet by altering protected detail components.

New browser job-package sessions and all actual bankbook uploads carry the strict flow marker. Require an existing matching document row and bytes, preserve the marker through context updates, clear stale filenames on delete, and store same-name replacements at unique paths. Legacy direct synthetic API contracts remain separate; never treat a filename as new-upload verification.


## Optional text drafting

Default provider is none. JBAI requires explicit provider/enabled settings plus environment credentials; tests inject fake transports and never call live services. Guidance accepts only server-owned public posting facts, selected canonical document labels and public notice text. Review explanations accept canonical codes only and reconstruct static field labels/rule wording; never pass stored messages, OCR values or applicant fields. Project inputs again immediately before transport, disable redirects, and do not log provider exceptions. Explanations are non-authoritative text displayed below rule results and cannot change decisions.


Required dynamic text uses trimmed emptiness checks at final-check, submit and review aggregation; whitespace, tabs and nonbreaking spaces must never establish a complete required field. Keep a synthetic API regression that verifies both submission refusal and NEEDS_REVIEW.


Generic submitted documents are immutable: deny deletes and uploads after submission. Generic replacements use fresh directories and replace rows in one save transaction; original bytes remain available if processing fails. Serialize owner-authorized generic mutations per application/event loop in the local ASGI process. Interrupted generic merges retain FAIL and mark only newly saved incomplete rows NEEDS_REVIEW. Preserve all legacy document assessment behavior.

## Resident explicit issue-label recovery (2026-11-30)

Keep the measured upper-right Korean-date reader unchanged. Only when it has no date and the upper title identifies a resident abstract, accept exactly one complete observed line starting with an existing issue label (발급일/발급일자/발행일/발행일자/발급년월일/교부일자), followed only by a valid numeric or Korean date. Every word must score at least .85. Count damaged/competing labeled lines before validation; never select a valid subset, an address-history date, a prose example or a guessed character. Retain source words/bbox and existing cross-page/date confidence checks. A recovered date does not waive the resident auto-PASS hold, history uncertainty, independent FAIL or identity policy.

`test_resident_issue_label.py` covers positive recovery, ambiguous/invalid/prose/no-label negatives, unchanged legacy dates and distinct requester/subject fields. Requester identity must never fill missing subject fields. The original generic qualification reader remains unchanged: only the notification contract selects its dedicated subscriber cells; do not add first-name/date matching for the development corpus.
