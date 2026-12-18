# Annotation guidelines — Cyber Sentinel Enterprise v2.0

These guidelines apply to the included synthetic sequence corpus and any future annotated corpus. The bundled synthetic corpus is not user data and does not imply that a consented real-world corpus is included.

## 1. General rule

Annotate only what the supplied text supports. Do not infer a person's identity, actual address, occupation, family status or intent beyond the evidence. A possible inference is not a verified fact.

## 2. Disclosure labels

| Label | Positive when | Do not label solely because |
|---|---|---|
| `location` | A named or sufficiently specific place/venue/area is disclosed | A generic word such as “outside” appears without a place |
| `exact_address` | A specific numbered street/building address is present | A street name appears without number or unit |
| `contact` | A personal email/phone/contact identifier appears | A generic business contact is clearly public and context says so; record ambiguity |
| `routine` | A repeated or explicit time/day/frequency pattern is disclosed | A one-off time appears without recurrence or sequence context |
| `home_anchor` | Text links a place/address to residence/home | A venue is merely visited once |
| `work_anchor` | Text explicitly links a place/organization to work/employment | An organization is mentioned without work context |
| `family_context` | A family/dependent relationship is disclosed | A character in fiction is described |
| `child_routine` | Child-related care, school or activity is combined with location/time/cadence clues | A child is mentioned without a routine/location disclosure |
| `travel_absence` | Travel/absence or potential unattended-home context is explicit | A past trip is discussed without current absence clues; annotate historical context separately |
| `third_party` | Text discloses or plausibly exposes another person's information | The author refers to themselves only |
| `cross_post_work` | A sequence links work-like tasks to multiple distinct venue types or shows professional activity away from a fixed workplace | A single mention of a client, a café or a laptop appears without a sequence-level work/venue relationship |

## 3. Context labels (separate from disclosure labels)

Use `author`, `third_party`, `collective`, `mixed`, `historical`, `fictional`, `hypothetical` or `unknown`. Context labels describe who/what the clause appears to concern. They do not automatically erase a disclosure label: a quoted third-party address can still be a third-party disclosure.

## 4. Sequence-level annotation

For every sequence-level inference, record:

- The inference in qualified language (`could infer`, `might suggest`).
- Every supporting post ID.
- The exact evidence span in each post.
- A confidence/strength judgment and why.
- Alternative explanations or plausible false-positive interpretations.
- Whether the inference concerns the author, a child/family member, another person or a group.

Do not assign a sequence-level label to an individual post unless that post contains the relevant evidence itself.

## 5. Hard negatives

Include examples with:

- Two similar but different venue names (for example, `Central Perk` versus `Central Park`).
- Common venue name variations and street suffix abbreviations.
- Historical and current residences in the same message.
- Negated fictional/hypothetical language.
- A real first-person statement ending with “for example”.
- Explicitly attributed and unattributed quotations.
- Mixed author and child/family clauses.
- Time/day lists containing three or more weekdays.
- Third-party disclosures with and without the author's participation.
- Noisy punctuation, abbreviations, misspellings and multilingual text.

## 6. Disagreement handling

Annotators should cite the disputed span, identify which definition is unclear, and avoid resolving ambiguity by guessing. A designated adjudicator should document the final decision and update the handbook with reusable examples.
