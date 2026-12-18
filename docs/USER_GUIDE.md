# User guide — Cyber Sentinel Enterprise v2.0

## 1. Purpose

Cyber Sentinel Enterprise v2.0 reviews multiple social-media drafts as one sequence. It looks for observable clues that may become more revealing when considered together, such as repeated venues, commute times, school/family activities, work tasks across public venues, residential landmarks and household-absence patterns.

A finding is a hypothesis for your review, not a verified fact. The app cannot know what a particular follower already knows or whether two similar descriptions refer to the same real-world place.

## 2. Start on Windows

1. Install Python 3.11, 3.12, 3.13 or 3.14 and the Python Launcher.
2. Extract the ZIP archive.
3. Double-click `run_windows.bat`.
4. Keep the terminal window open.
5. Open `http://127.0.0.1:8000` in Chrome, Edge or another modern browser.

The launcher creates a local virtual environment, installs required dependencies and starts the server. Initial installation requires access to the configured Python package index. Later local analysis does not call an external AI API.

## 3. Start on macOS or Linux

From the extracted project folder:

```bash
./run_local.sh
```

Or create a virtual environment and install manually:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m app.cli serve
```

Open `http://127.0.0.1:8000`. Do not expose the service to a LAN or the internet. Stop it with `Ctrl+C` in the terminal.

## 4. Switch dark/white appearance

The top-right **Switch to white mode** / **Switch to dark mode** button changes the interface appearance immediately. The choice is remembered in this browser using one local-storage entry containing only `light` or `dark`. Draft text, findings and recommendations are not stored by this theme preference. If browser storage is unavailable, the switch still works for the current page, but the choice may not persist after reload.

The first page load follows the saved theme preference; if none exists, it follows the browser/operating-system appearance preference.

## 5. Enter draft posts

In **Your draft sequence**:

- Put one draft in each block.
- Separate drafts with one or more blank lines.
- You may paste several prepared drafts at once.
- The interface displays the number of drafts detected.

For example:

```text
Coffee at Central Perk on 5th.

Lunch at Central Perk again.

Working from Central Perk today.
```

Select **Analyze sequence**. The application assigns temporary IDs such as `Draft 1`, `Draft 2` in the order pasted.

## 6. Import CSV

Use **Import CSV** to select a UTF-8 CSV file. It must include a `text` or `place_hint` header. Optional supported headers are:

`id,created_at,posted_at,event_at,place_hint,media_text,image_text,image_description,platform,source_post_id,audience_visibility,edited_from,deleted_previous`

A sample is included at `app/data/sample_posts.csv`. Duplicate headers, unsupported columns, malformed rows and invalid `deleted_previous` values are rejected with an explanatory error. Empty rows are skipped with a warning.

## 7. Understand the report

The result page contains:

- **Screening score:** a transparent prioritization score from 0 to 100; not a probability.
- **Findings:** the possible inference and why several drafts may support it.
- **Supporting evidence:** post IDs and short excerpts. The full supporting ID list is retained internally/exported even when visible excerpts are capped.
- **Affected subject:** author, third party, mixed or collective context where the text supports attribution.
- **Confidence/impact:** qualitative review labels, not calibrated model metrics.
- **Precautions and limitations:** what to reconsider and what the detector cannot establish.
- **Recommendations:** one context-matched ready-to-use replacement and two distinct alternatives for each affected draft, or `manual_review_required` where the residual scanner cannot verify the known risk cues.

Review every finding. Ask whether the supporting drafts actually concern the same place/person/event. A landmark cluster does not prove a common area; activity across venues does not prove a job; a home-area cue does not identify an exact address.

## 8. Recommendations and manual review

For each affected draft, the recommendation card presents:

1. **Best ready-to-post version:** a context-matched, privacy-minimal replacement chosen for that particular draft (for example, a neutral progress statement for a work/venue disclosure, rather than a generic warning).
2. **Two other distinct versions:** alternative neutral phrasings. They are different options, not duplicates of the primary suggestion.
3. **Typed details generalized:** the engine keeps person, place, organization, address, contact and schedule targets separate. A human name is not intentionally treated as a place, and a company or institution is not treated as an individual.
4. **0 detected residuals:** the local scanner did not find the known identifiers or risk-family cues it checks in the replacement. This is not a mathematical or real-world guarantee of zero privacy risk.

The rewrite intentionally removes details that carry the detected risk. It may therefore change the original meaning or omit factual specifics. Read the replacement before using it. Do not publish it automatically.

If the status is `manual_review_required`, the analyzer could not verify the known cues were removed. It should not present the draft as automatically safe. Manually revise the evidence-linked details and re-run the analysis.

## 9. Pagination and export

Findings are shown 100 per page in the browser. Recommendations are shown 50 per page. Context/data-quality notes are bounded in the visible panel. Use Previous/Next to review pages.

Select **Export JSON** to retrieve the complete findings set and recommendation list. The evidence graph has independent size limits and can be marked `truncated`; all findings can still be present when the graph is truncated. CLI export also contains every finding:

```bash
python -m app.cli analyze drafts.csv --output report.json
```

Reports may contain sensitive information. Store, transfer and delete them accordingly.

## 10. Clear and close

Use **Clear** to erase the input field and current results in the page. Closing or refreshing the page clears page memory. The application has no server-side draft history or database. Browser memory, browser extensions, OS swap/crash dumps, backups, screen captures and files you export are outside its control.

## 11. Media limitations

The application does not inspect image pixels or media files. It accepts optional text supplied by the user in `media_text`, `image_text` and `image_description`. Manually inspect photographs, video/audio, OCR/EXIF data, house numbers, school logos, badges, screens, reflections and background landmarks.

## 12. Safe-use checklist

Before posting, ask:

1. Does this reveal a current place, schedule, relationship or absence window?
2. Do other drafts reveal the missing part of the story?
3. Are the same aliases, venue types or landmarks repeated?
4. Does the sequence include information about a child or another person that they did not consent to share?
5. Did a rewrite actually remove the sensitive details without leaving a meaningful clue?

No finding is not proof of safety. The detector is English-centered and rule-based, and it cannot anticipate every inference a motivated viewer may make.
