# Package E: Photo reading, judges, variations

10 items: 0 P0, 5 P1, 5 P2, 0 P3

## JUDGE-01 (P1, bug, TRACED) The live photo reader sends a schema over the API limit: 25 nullable (union) parameters, limit 16 for the current default model

- **Where:** `engine/design_spec.py:474`
- **Evidence:** Counted in the schema built by design_spec.json_schema(): 25 anyOf parameters on main, 26 in pr334/pr385/pr386 (orientation adds one). Official structured-output docs: at most 16 parameters with union types per request on Claude 5.5 and earlier; later models have no such limit. understand.AnthropicProvider defaults to the current default model The API was not called (read-only brief), so the 400 itself is inferred from the docs. JUDGE_CALIBRATION.md l.123-129 and l.297: the API path has never been run; test_design_spec only checks the request is built.
- **Effect:** Every photo without a recorded reading, i.e. every real customer photo, should fail at the first step with a 400. contract.read_spec and job.step_understand have no other reader.
- **Fix:** Move the reader to the current default model, or replace nullables with sentinel enum values / split the schema below 16 unions. Add a CI test that counts unions, and one live smoke call before launch.
- **In #334:** . **Effort:** S

## JUDGE-06 (P1, bug, CONFIRMED) The value in a customer request is discarded: "ruby" becomes emerald, "white gold" becomes yellow

- **Where:** `engine/variations.py:539`
- **Evidence:** plan_variations(n=4): rg154 (rose) + "white gold" -> yellow; "ruby stones" -> emerald green; mermaid and fivestone (white) + "rose gold" -> yellow; fivestone + "smaller stones" or "remove the stones" -> no matching edit and declined = []; "engrave the name Sara" -> generic hand engraving, name lost. parse_request returns attribute names only. The passing test ("rose gold please" on a yellow ring) matches the default order by luck.
- **Effect:** The customer sees variations that ignore what they typed, with no message.
- **Fix:** Return (attribute, value) from parse_request and put that value in the first edit; decline explicitly what cannot be mapped.
- **In #334:** . **Effort:** M

## JUDGE-10 (P1, bug, CONFIRMED) Truncated or thinking-only model answers crash all four live judges; API errors escape the retry-reading step

- **Where:** `engine/understand.py:290`
- **Evidence:** Fake clients: thinking-only answer with stop_reason max_tokens -> StopIteration in the reader, design judge and render judge; it also escapes check_reading, whose except is (RuntimeError, ValueError, OSError); truncated JSON -> JSONDecodeError. anthropic 1.15.0 APIError is an AnthropicError, not one of those types. Only "refusal" is ever checked; there is no re-ask. In variations a refusal returns None = pending for ever.
- **Effect:** One long answer or one API error ends a paid job instead of being asked again.
- **Fix:** One shared call helper: accept only stop_reason end_turn, retry once with a larger max_tokens, map APIError and parse errors to one typed error every caller handles.
- **In #334:** . **Effort:** S

## JUDGE-11 (P1, bug, CONFIRMED) Launch A/B judge allows 1024 tokens with always-on thinking, no schema, and asks each pair once

- **Where:** `engine/ab_judge.py:152`
- **Evidence:** Fake client: thinking-only, truncated and refused answers all give "ValueError: substring not found". the current default model thinks by default and thinking counts against max_tokens. launch_gate_judge asks one question per pair; the A/B side is fixed by a hash of the pair id, never swapped.
- **Effect:** The final blind A/B can fail on token length, and a position bias would go straight into the ship decision.
- **Fix:** Structured output, max_tokens 16000, stop_reason check; ask each pair in both orders and require agreement.
- **In #334:** . **Effort:** S

## JUDGE-12 (P1, workflow, CONFIRMED) Missing legibility/signature evidence counts as a perfect 4

- **Where:** `engine/judge.py:1293`
- **Evidence:** A judgment with no gate fields whose own verdict is "different" still returns MATCH. Recorded designs without gates include CB02, CB03, CB08, CB18, CB21, H1-H3, H6. test_rubric_v3_gates asserts this behaviour on purpose for old recordings.
- **Effect:** Lost lettering or a lost house signature passes on those designs with no evidence.
- **Fix:** Require gates when rubric_version >= 3; re-judge old recordings; missing = could not verify.
- **In #334:** . **Effort:** S

## JUDGE-17 (P2, bug, CONFIRMED) Phone photos under 1.5 MB reach the reader and the design judge sideways

- **Where:** `engine/understand.py:213`
- **Evidence:** A JPEG with EXIF orientation 6 went through both _png_b64 functions unrotated (200x100 instead of 100x200, tag lost). The web form returns JPEGs under 1.5 MB untouched; larger ones are redrawn. Only preprocess.py applies exif_transpose, and step_understand and verify read the raw photo.
- **Effect:** The reader sees a rotated ring while image-to-3D sees it upright: wrong view, layout and proportions scores.
- **Fix:** ImageOps.exif_transpose in both helpers, or once when the photo is downloaded.
- **In #334:** . **Effort:** S

## JUDGE-18 (P2, bug, TRACED) A failed image download crashes the whole variation job after paying

- **Where:** `engine/variations.py:936`
- **Evidence:** download() raises an HTTP error, not TripoError; _paid_edit and generate_concept_images catch only TripoError, so the task is not booked in the budget either.
- **Effect:** One expired image link loses every other variation in the request.
- **Fix:** Wrap download and image decoding errors in TripoError.
- **In #334:** . **Effort:** S

## JUDGE-20 (P2, security)

- Open. Details are withheld while the repo is public and are added with the fix.

## NOTESB-07 (P2, bug, TRACED) Brand-resemblance flags never reach the customer or spec sheet; the promised checkout acknowledgment does not exist

- **Where:** `engine/variations.py:680`
- **Evidence:** knowledge/expert/design_vocabulary/README.md:18 policy: flag + user acknowledgment. understand.py:97 extracts brand_markers; variations.py:680-681 writes flag text 'acknowledgment logged at checkout'; to_contract (l.1384-1396) drops flags; contract.stage_analyze result has no brand field; grep of web/app, web/lib, contract.py, job.py for 'brand' finds only CSS. brand_markers.yaml is read by no code.
- **Effect:** A copy of a protected signature design is sold with no notice or recorded acknowledgment (legal exposure); the flag text claims a log that does not exist.
- **Fix:** contract.stage_analyze: add result['brand_notice']=spec.brand_markers; web checkout: show it and require a checkbox stored on the order; update web/ENGINE_CONTRACT.md. Self-check: contract test with a recorded reading carrying a brand marker returns brand_notice.
- **In #334:** . **Effort:** M

## ORCH-25 (P2, bug, TRACED) The distinct_items, occluded_fraction and hidden_key_sides checks never run on a customer photo

- **Where:** `engine/photo_gate.py:277`
- **Evidence:** They need a `view` reading; the gate runs before understanding, contract passes no views, and no other engine module produces those three fields (grep of understand/job/contract). test_photo_gate passes them by hand.
- **Effect:** Two different rings in one photo, or a half-hidden ring, goes on to paid generation.
- **Fix:** Have the reader return these fields and re-apply the gate after understand.
- **In #334:** . **Effort:** M
