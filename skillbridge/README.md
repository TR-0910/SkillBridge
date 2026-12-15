# SkillBridge: Data-Driven Career Guidance and Upskilling System

Flask + SQLite + Bootstrap web app. Students build a profile, see ranked job matches with a
match percentage, find missing skills, get course links, and track applications.

## Run it

```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py                                         # open http://127.0.0.1:5000
```

The database (`career.db`) is created on first run and seeded from `data/jobs.csv`.
Set `SECRET_KEY` in your environment before sharing the app with anyone.

## How it maps to your methodology slide

| Methodology step | Where it lives |
|---|---|
| Data collection, cleaning, duplicates removed | `job_sources.py` (`CSVJobSource`, `dedupe`), `db.load_jobs` |
| Skill extraction from jobs and resume | `skills.py`, dictionary in `data/skills.csv` |
| Student profile (education, skill levels, projects, certificates) | `/profile` route, `profile.html` |
| TF-IDF + cosine similarity ranking | `recommender.Recommender.rank` |
| Match score: matched / partial / missing | `recommender.Recommender.analyze`, the colour bar in the UI |
| Missing skills ranked by importance, shown before applying or after rejection | `Recommender.demand`, `job.html`, `tracker.html` |
| Courses with links to original pages | `recommender.CourseCatalog`, `data/courses.csv` |
| Application tracking (Saved, Applied, Interview, Selected/Rejected) | `/applications` routes |
| Profile update recalculates the score | Scores are computed on request, so saving the profile is enough |

## Domains covered

The skill dictionary (`data/skills.csv`, 63 skills) and the sample jobs (`data/jobs.csv`, 60 roles) cover
software, electronics and IoT, plus Aerospace & Aviation, Mechanical & Manufacturing, Electrical/Automotive/Energy,
Chemical & Process, Civil & Construction, Design & Creative, and Business & Management.

Roles tagged `sample-role` are illustrative examples for the prototype, not live openings; their apply
links open a LinkedIn search for that role title.

### Adding more
- **Skill**: add a row to `data/skills.csv` (`category,skill,aliases`). Aliases are matched as whole words,
  so avoid very short or generic aliases (e.g. `sem`, `automation`) that would match unrelated text.
- **Job**: add a tab-separated row to `data/jobs.csv` and list its skills after `Requirements:` using the exact
  skill names. New rows are loaded automatically on the next start (or run `flask --app app refresh-jobs`).
  Do not open and re-save `jobs.csv` in Excel, which can replace the tabs.
- **Course**: add a row to `data/courses.csv` (`skill` in lowercase, exactly as in `skills.csv`). Skills
  without a curated row automatically show Coursera, NPTEL/Swayam and YouTube search links.
- The database `career.db` is created and seeded on first run and is git-ignored; delete it to re-seed.

## Resume scanner (auto-fill)

On **My Profile**, upload a PDF, DOCX or TXT resume (max 2 MB). `POST /profile/scan` reads it in memory,
fills the form, and highlights what it filled. Nothing is saved until the user reviews and presses Save,
and the file itself is never stored. All logic is in `resume_parser.py` and uses no ML:

1. **File to text**: `pypdf` for PDF, `zipfile` + XML for DOCX, plain decode for TXT.
2. **Sections**: a line that exactly matches a known heading (Education, Projects, Certifications,
   Objective/Summary, Experience, Skills...) starts a new section.
3. **Text fields**: Education = the degree/college lines; Projects, Certificates and Interests = those sections.
4. **Skills**: matched with the same regex dictionary used for jobs (`SkillDictionary.count`).
   Level guess: 1 mention = Beginner, 2-3 = Intermediate, 4+ = Advanced; a skill used in a project or
   internship is at least Intermediate. The Education section is ignored when counting.
5. **Merge**: a scan only raises levels. It never lowers what the user already set.

Limits: needs a text-based file (scanned images are rejected), headings must be standard, and levels are estimates.

## How scoring works

- **Match %** = (matched + 0.5 x partial) / required skills. Intermediate or Advanced counts as matched,
  Beginner as partial.
- **Ranking** = 0.4 x TF-IDF cosine similarity (scaled to 0-1) + 0.6 x skill coverage. Change the
  weights in `config.py`.
- **Skill importance** = share of all jobs in the database that list the skill (market demand).
- Everything is explainable: the page shows exactly which skills drove the score.

## Where to extend it (space left on purpose)

| Improvement | Plug-in point |
|---|---|
| Live job feeds (Adzuna, Jooble, etc.) | Implement `APIJobSource.fetch()` in `job_sources.py`, call it in `refresh-jobs` (`flask --app app refresh-jobs`) |
| Better matching (Sentence-BERT, embeddings) | Replace the vectorizer inside `Recommender`; keep `rank()` / `analyze()` signatures |
| Curated courses | Add rows to `data/courses.csv` (`skill,title,platform,url`); they appear before the search links |
| Weight skills by importance in the match % | Use `Recommender.demand` inside `analyze()` |
| Skill synonyms and new skills | Edit `data/skills.csv`; run `refresh-jobs` after adding jobs |
| Multilingual UI, mobile app, salary data | Add columns to `jobs`, new templates, or a JSON API on top of `Recommender` |
| Outcome feedback (learn from Selected/Rejected) | `applications` table already stores outcomes |
| Admin page to add or edit jobs | New blueprint using `db.load_jobs` |

## Known limits (be upfront about these in your review)

- `data/jobs.csv` holds 32 **sample** jobs from fictional companies. Replace or extend it with a real
  dataset or API before claiming real market coverage.
- Course links without curated rows fall back to Coursera, Udemy and YouTube search pages, not specific courses.
- Resume scanning is rule-based, so unusual headings or layouts may be missed; the user always reviews first.
- Skill extraction is dictionary-based, so skills outside `skills.csv` are invisible to the system.
- No CSRF protection or email verification yet (Flask-WTF is the natural next step). Fine for a demo,
  not for public deployment.
