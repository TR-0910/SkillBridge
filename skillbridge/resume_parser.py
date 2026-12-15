"""Simple resume scanner: file -> plain text -> sections -> profile fields + skill levels.

No ML. It reuses the skill dictionary (data/skills.csv) that already powers job matching, so a
skill found in a resume is always a skill the rest of the app understands.
"""
import io
import os
import re
import zipfile
from html import unescape

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class ResumeError(Exception):
    """A problem the user can fix (wrong file type, scanned PDF, ...). Message is shown as-is."""


# ---------------------------------------------------------------- 1. file -> text
def read_text(filename, data):
    ext = os.path.splitext((filename or "").lower())[1]
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeError("Unsupported file type. Upload a PDF, DOCX or TXT resume.")
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            raw = "\n".join((page.extract_text() or "") for page in reader.pages)
        elif ext == ".docx":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                xml = z.read("word/document.xml").decode("utf-8", "ignore")
            xml = re.sub(r"</w:p>|<w:br\s*/>", "\n", xml)      # paragraph / line break -> newline
            xml = re.sub(r"<w:tab\s*/>", " ", xml)
            raw = unescape(re.sub(r"<[^>]+>", "", xml))        # drop remaining tags
        else:
            raw = data.decode("utf-8", "ignore")
    except ResumeError:
        raise
    except Exception:
        raise ResumeError("Could not read that file. Make sure it is a valid, unprotected PDF/DOCX/TXT.")
    text = _clean(raw)
    if len(text) < 30:
        raise ResumeError("No readable text found. If this is a scanned image PDF, upload a text-based "
                          "PDF or a DOCX instead.")
    return text


def _clean(raw):
    lines = []
    for line in raw.replace("\r", "\n").split("\n"):
        line = re.sub(r"^[\s•●▪■◦○·*–—-]+", "", line)          # leading bullet characters
        line = re.sub(r"[ \t\u00a0]+", " ", line).strip()
        lines.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# ---------------------------------------------------------------- 2. text -> sections
# Heading text (lowercase) -> section key. A line is a heading only if it equals one of these.
_HEADINGS = {
    "education": ["education", "educational qualification", "educational qualifications",
                  "academic qualification", "academic qualifications", "academics",
                  "academic details", "education details"],
    "projects": ["projects", "project", "academic projects", "mini projects", "personal projects",
                 "academic and mini projects", "project work", "projects undertaken"],
    "certificates": ["certifications", "certification", "certificates", "courses",
                     "certifications and workshops", "certifications & workshops",
                     "courses and certifications", "courses & certifications", "licenses",
                     "training", "workshops", "online courses"],
    "interests": ["objective", "career objective", "summary", "professional summary", "profile",
                  "about me", "interests", "areas of interest", "career interests",
                  "career aspirations", "aspirations"],
    "experience": ["experience", "work experience", "internship", "internships",
                   "internship experience", "professional experience"],
    "other": ["skills", "technical skills", "key skills", "core competencies", "achievements",
              "awards", "languages", "declaration", "references", "extracurricular",
              "extracurricular activities", "positions of responsibility", "hobbies",
              "publications", "personal details", "personal information", "contact"],
}
_HEADING_LOOKUP = {h: key for key, names in _HEADINGS.items() for h in names}


def _heading_key(line):
    norm = re.sub(r"[^a-z&/ ]", "", line.lower()).strip()
    return _HEADING_LOOKUP.get(norm) if 0 < len(line) <= 45 else None


def split_sections(text):
    sections, current = {}, "header"
    for line in text.split("\n"):
        key = _heading_key(line)
        if key:
            current = key
            sections.setdefault(current, [])
        elif line:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v) for k, v in sections.items()}


# ---------------------------------------------------------------- 3. sections -> profile fields
_DEGREE = re.compile(r"\b(b\.?\s?e\.?|b\.?\s?tech|m\.?\s?tech|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|"
                     r"bachelor|master|diploma|engineering)\b", re.I)
_INSTITUTE = re.compile(r"\b(college|university|institute|school|vtu|iit|nit)\b", re.I)


def _education(section):
    lines = [l for l in section.split("\n") if l]
    picked = [l for l in lines if _DEGREE.search(l) or _INSTITUTE.search(l)][:2] or lines[:2]
    return ", ".join(picked)[:200]


def _block(section, limit):
    return section.strip()[:limit]


# ---------------------------------------------------------------- 4. skills + rough levels
def estimate_levels(text, sections, skill_dict):
    """Rule of thumb (explainable, not ML):
         mentioned once -> Beginner(1); 2-3 times -> Intermediate(2); 4+ times -> Advanced(3);
         used in a project or internship -> at least Intermediate(2).
       The Education section is ignored for counting ("C.S.E" would otherwise look like the C language).
    """
    body = "\n".join(v for k, v in sections.items() if k != "education") or text
    counts = skill_dict.count(body)
    applied = skill_dict.extract(sections.get("projects", "") + "\n" + sections.get("experience", ""))
    levels = {}
    for skill, c in counts.items():
        if c == 0:
            continue
        lv = 1 if c == 1 else 2 if c <= 3 else 3
        if skill in applied:
            lv = max(lv, 2)
        levels[skill] = lv
    return levels


def parse_resume(text, skill_dict):
    sections = split_sections(text)
    return {
        "education": _education(sections.get("education", "")),
        "interests": " ".join(sections.get("interests", "").split())[:250],
        "projects": _block(sections.get("projects", ""), 800),
        "certificates": _block(sections.get("certificates", ""), 600),
        "skills": estimate_levels(text, sections, skill_dict),
    }
