# BibTeX Citation Checker — Field Rules & Conservative Strategy

This file is loaded by `llm_citation_checker.py` and injected into the LLM
system prompt. It defines which fields are expected per entry type and how
the checker should behave.

---

## 1. Conservative Correction Strategy

The checker follows a **conservative strategy**:

1. **Keep what exists.** Never remove a field that is already present in the
   entry, even if it is not listed as required or keep-if-present.
2. **Revise only when clearly wrong.** If an existing field's value is
   demonstrably incorrect (e.g. wrong year, misspelled journal name, wrong
   DOI), propose a correction with evidence. Minor formatting or
   capitalisation differences are **not** grounds for correction.
3. **Add only truly missing required fields.** If a field marked *required*
   in the table below is absent, and you can find a reliable value online,
   propose adding it. Never invent values — if you cannot verify the value,
   leave the field absent and note the gap.
4. **Never add optional fields.** Fields marked *keep-if-present* should
   only be verified/revised when they already exist. Do **not** add them.
5. **Never touch protected fields.** Fields listed in the protected list
   must never be modified, added, or removed.

### Protected Fields (never modify)

These fields are local metadata and must be left untouched:

| Field          | Reason                              |
|----------------|-------------------------------------|
| `file`         | Local file path                     |
| `abstract`     | May be user-edited                  |
| `keywords`     | May be user-curated                 |
| `langid`       | Locale setting                      |
| `urldate`      | Records when user accessed the URL  |
| `annotation`   | User notes                          |
| `addendum`     | User additions                      |
| `note`         | User notes                          |
| `comment`      | User notes                          |
| `owner`        | Library metadata                    |
| `timestamp`    | Library metadata                    |
| `groups`       | Library metadata                    |
| `author+an`    | BibLaTeX annotation metadata        |
| `shorttitle`   | User preference                     |
| `shortjournal` | User preference                     |

---

## 2. Field Rules per Entry Type

Each table lists fields in two categories:

- **Required** — Must be present. Add if missing and verifiable.
- **Keep-if-present** — Verify/revise only if the entry already contains it.
  Never add.

BibLaTeX aliases are shown in parentheses. The checker should recognise
both forms (e.g. `year` and `date`, `journal` and `journaltitle`).

---

### @article — Journal article

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `journal` (`journaltitle`), `year` (`date`)    |
| **Keep-if-pres.**| `volume`, `number`, `pages`, `doi`, `issn`, `url`, `publisher`, `month` |

---

### @inproceedings — Conference paper

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `booktitle`, `year` (`date`)                   |
| **Keep-if-pres.**| `pages`, `doi`, `url`, `publisher`, `editor`, `volume`, `number`, `series`, `address`, `organization`, `isbn`, `eventtitle`, `month` |

---

### @book — Whole book

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author` or `editor`, `title`, `publisher`, `year` (`date`)       |
| **Keep-if-pres.**| `volume`, `number`, `series`, `address`, `edition`, `isbn`, `doi`, `url`, `month` |

---

### @incollection — Chapter / section in a book

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `booktitle`, `publisher`, `year` (`date`)      |
| **Keep-if-pres.**| `editor`, `chapter`, `pages`, `volume`, `number`, `series`, `type`, `address`, `edition`, `isbn`, `doi`, `url`, `month` |

---

### @inbook — Part of a book (by same author)

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author` or `editor`, `title`, `booktitle`, `year` (`date`)       |
| **Keep-if-pres.**| `chapter`, `pages`, `publisher`, `volume`, `number`, `series`, `type`, `address`, `edition`, `isbn`, `doi`, `url`, `month` |

---

### @phdthesis — Doctoral thesis

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `school` (`institution`), `year` (`date`)      |
| **Keep-if-pres.**| `type`, `address`, `doi`, `url`, `month`                          |

---

### @mastersthesis — Master's thesis

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `school` (`institution`), `year` (`date`)      |
| **Keep-if-pres.**| `type`, `address`, `doi`, `url`, `month`                          |

---

### @techreport — Technical report

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `institution`, `year` (`date`)                 |
| **Keep-if-pres.**| `type`, `number`, `address`, `doi`, `url`, `month`                |

---

### @proceedings — Conference proceedings volume

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `title`, `year` (`date`)                                          |
| **Keep-if-pres.**| `editor`, `volume`, `number`, `series`, `address`, `publisher`, `organization`, `isbn`, `doi`, `url`, `month` |

---

### @online / @electronic — Web resource

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `title`, `year` (`date`), `url`                                   |
| **Keep-if-pres.**| `author`, `editor`, `month`, `doi`                                |

---

### @misc — Miscellaneous / catch-all

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `title`                                                           |
| **Keep-if-pres.**| `author`, `howpublished`, `year` (`date`), `doi`, `url`, `month`  |

---

### @unpublished — Unpublished work

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`                                                 |
| **Keep-if-pres.**| `year` (`date`), `url`, `month`                                   |

---

### @manual — Technical manual / documentation

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `title`                                                           |
| **Keep-if-pres.**| `author`, `organization`, `address`, `edition`, `year` (`date`), `doi`, `url`, `month` |

---

### @patent — Patent

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `author`, `title`, `number`, `year` (`date`)                      |
| **Keep-if-pres.**| `holder`, `type`, `url`, `doi`, `month`                           |

---

### @standard — Published standard (ISO, IEEE, etc.)

| Category         | Fields                                                            |
|------------------|-------------------------------------------------------------------|
| **Required**     | `title`, `organization` (`institution`), `number`, `year` (`date`)|
| **Keep-if-pres.**| `author`, `doi`, `url`, `version`, `month`                        |

---

## 3. Decision Flowchart (for each field in an entry)

```
Field exists in entry?
├─ YES
│   ├─ Is the field protected?
│   │   ├─ YES → SKIP — do not touch
│   │   └─ NO  → Search online for the correct value
│   │       ├─ Online value matches local → mark as VERIFIED
│   │       └─ Online value differs clearly → propose CORRECTION
│   │           (only if evidence is strong; ignore minor formatting)
└─ NO
    ├─ Is the field required for this entry type?
    │   ├─ YES → Search online for the value
    │   │   ├─ Found reliably → propose ADDITION
    │   │   └─ Not found     → note as MISSING (do not invent)
    │   └─ NO  → SKIP — do not add optional fields
```

---

## 4. Correction Confidence Thresholds

| Confidence | Action                                                      |
|------------|-------------------------------------------------------------|
| **high**   | Propose correction / addition.                              |
| **medium** | Propose correction but flag for manual review.              |
| **low**    | Do **not** propose correction. Report finding as a warning. |

---

## 5. Notes for the LLM

- Treat `year` and `date` as equivalent. If the entry uses `date`, return
  corrections under `date`. If it uses `year`, return corrections under
  `year`. Return both only when both fields exist in the original entry.
- Treat `journal` and `journaltitle` the same way — match whichever field
  the entry actually contains.
- Do **not** normalise field values to a different format (e.g. do not
  convert `date = {2025-07-28}` to `year = {2025}`).
- Page ranges should keep the original delimiter (`--`, `-`, or `–`).
- Author names must stay in their original format (`{Last, First and …}`
  or `{First Last and …}`). Do not reorder or reformat names unless a name
  is demonstrably misspelled.
- When verifying, use DOI resolution as the most authoritative source,
  followed by the publisher page, then Google Scholar.
