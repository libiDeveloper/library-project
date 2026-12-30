# -*- coding: utf-8 -*-
"""
ממיר פרקי Markdown של ספר הפרויקט ל-HTML (עבור docs/ספר-פרויקט.html).

מטפל ב:
  * כותרות (# .. ####)
  * פסקאות, **מודגש**, *נטוי*, `קוד`
  * טבלאות markdown (עם יישור לפי שורת המפריד)
  * רשימות (מקוננות), ציטוטים (>), קו אופקי
  * בלוקי קוד (``` ... ```)
  * תמונות: ![כיתוב](נתיב)  ->  <figure><img ...><figcaption>כיתוב</figcaption></figure>
  * מתמטיקה: $$...$$ (תצוגה) ו-$...$ (בשורה) — נשמרת כטקסט מונוספייס RTL-safe
"""
import hashlib
import html
import re
import sys

IMAGE_RE = re.compile(r"^!\[(.*?)\]\((.+?)\)\s*$")
# שורה של מספר תמונות זו לצד זו: ![כיתוב](נתיב) ![כיתוב](נתיב)
IMG_ONE_RE = re.compile(r"!\[(.*?)\]\((.+?)\)")
ROW_RE = re.compile(r"^(?:!\[.*?\]\(.+?\)\s*){2,}$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
UL_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
OL_RE = re.compile(r"^(\s*)\d+\.\s+(.*)$")
HR_RE = re.compile(r"^(-{3,}|\*{3,}|_{3,})$")
TABLE_SEP_RE = re.compile(r"^:?-{2,}:?$")


def esc(s):
    return html.escape(s, quote=False)


def inline(text):
    """ממיר סימון בשורה: קוד, מתמטיקה, מודגש, נטוי, קישורים."""
    text = text.replace("\\|", "|")
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        # קוד בשורה
        if ch == "`":
            j = text.find("`", i + 1)
            if j > i:
                out.append("<code>" + esc(text[i + 1:j]) + "</code>")
                i = j + 1
                continue
        # מתמטיקה בשורה
        if ch == "$":
            if text.startswith("$$", i):
                j = text.find("$$", i + 2)
                if j > i:
                    out.append('<span class="math">' + esc(text[i + 2:j]) + "</span>")
                    i = j + 2
                    continue
            else:
                j = text.find("$", i + 1)
                if j > i and "\n" not in text[i:j]:
                    out.append('<span class="math">' + esc(text[i + 1:j]) + "</span>")
                    i = j + 1
                    continue
        # מודגש
        if text.startswith("**", i):
            j = text.find("**", i + 2)
            if j > i:
                out.append("<strong>" + inline(text[i + 2:j]) + "</strong>")
                i = j + 2
                continue
        # נטוי
        if ch == "*" and not text.startswith("**", i):
            j = text.find("*", i + 1)
            if j > i and "\n" not in text[i:j]:
                out.append("<em>" + inline(text[i + 1:j]) + "</em>")
                i = j + 1
                continue
        # קישור [טקסט](כתובת)
        if ch == "[":
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", text[i:])
            if m:
                out.append('<a href="%s">%s</a>' % (esc(m.group(2)), inline(m.group(1))))
                i += m.end()
                continue
        out.append(esc(ch))
        i += 1
    return "".join(out)


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", line)]


def render_table(rows):
    if len(rows) > 1 and all(TABLE_SEP_RE.match(c) for c in rows[1] if c):
        header, body = rows[0], rows[2:]
    else:
        header, body = None, rows
    ncols = max(len(r) for r in rows)
    out = ['<table>']
    if header is not None:
        out.append("<thead><tr>")
        for c in header + [""] * (ncols - len(header)):
            out.append("<th>" + inline(c) + "</th>")
        out.append("</tr></thead>")
    out.append("<tbody>")
    for r in body:
        out.append("<tr>")
        for c in r + [""] * (ncols - len(r)):
            out.append("<td>" + inline(c) + "</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def render_list(lines, i):
    """מטפל ברשימה (עם קינון לפי הזחה). מחזיר (html, index חדש)."""
    items = []  # (indent, ordered, text)
    n = len(lines)
    while i < n:
        line = lines[i]
        m_ul = UL_RE.match(line)
        m_ol = OL_RE.match(line)
        if m_ul:
            items.append((len(m_ul.group(1)), False, m_ul.group(2)))
            i += 1
        elif m_ol:
            items.append((len(m_ol.group(1)), True, m_ol.group(2)))
            i += 1
        elif line.strip() == "":
            # רווח בתוך רשימה — ממשיכים אם השורה הבאה היא פריט
            nxt = lines[i + 1] if i + 1 < n else ""
            if UL_RE.match(nxt) or OL_RE.match(nxt):
                i += 1
                continue
            break
        else:
            break

    out = []
    stack = []  # (indent, tag)
    li_open = False  # האם ה-<li> של הפריט הקודם עדיין פתוח (לרשימה מקוננת)

    def close_li():
        nonlocal li_open
        if li_open:
            out.append("</li>")
            li_open = False

    for indent, ordered, text in items:
        tag = "ol" if ordered else "ul"
        if not stack:
            out.append("<%s>" % tag)
            stack.append((indent, tag))
        elif indent > stack[-1][0]:
            # רשימה מקוננת — נכנסת לתוך ה-<li> של הפריט הקודם
            out.append("<%s>" % tag)
            stack.append((indent, tag))
        else:
            closed_nested = False
            while len(stack) > 1 and indent < stack[-1][0]:
                close_li()
                out.append("</%s>" % stack.pop()[1])
                # סגירת ה-<li> של הפריט האב שבתוכו הייתה הרשימה המקוננת
                out.append("</li>")
                closed_nested = True
            if closed_nested:
                # חזרנו לרמה של רשימת אב: ה-<li> של האב נסגר יחד עם הרשימה המקוננת,
                # ולכן פותחים <li> חדש בלי לסגור שוב.
                pass
            elif indent > stack[-1][0]:
                out.append("<%s>" % tag)
                stack.append((indent, tag))
            elif tag != stack[-1][1]:
                close_li()
                out.append("</%s><%s>" % (stack.pop()[1], tag))
                stack.append((indent, tag))
            else:
                close_li()
        out.append("<li>" + inline(text))
        li_open = True
    close_li()
    while stack:
        out.append("</%s>" % stack.pop()[1])
    return "".join(out), i


def slug(text):
    """מזהה עוגן (id) לכותרות: ASCII בלבד, יציב, ייחודי."""
    t = re.sub(r"<[^>]+>", "", text)
    base = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower() or "h"
    return base[:40] + "-" + hashlib.md5(t.encode("utf-8")).hexdigest()[:6]


def heading_id(raw):
    """מזהה קבוע לכותרות שמופיעות בתוכן העניינים (פרק N, N.M, N.M.K)."""
    t = raw.strip()
    m = re.match(r"^פרק\s+(\d+)", t)
    if m:
        return "ch-%s" % m.group(1)
    m = re.match(r"^(\d+(?:\.\d+)+)\b", t)
    if m:
        return "s-%s" % m.group(1)
    return slug(t)


def render_md(text):
    lines = text.splitlines()
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue

        # בלוק קוד
        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + esc("\n".join(buf)) + "</code></pre>")
            continue

        # הערת HTML
        if s.startswith("<!--"):
            while i < n and "-->" not in lines[i]:
                i += 1
            i += 1
            continue

        # מתמטיקה בתצוגה: $$ ... $$ (שורה אחת או כמה שורות)
        if s.startswith("$$"):
            buf = [s]
            if not (len(s) > 2 and s.endswith("$$")):
                i += 1
                while i < n and not lines[i].strip().endswith("$$"):
                    buf.append(lines[i].strip())
                    i += 1
                if i < n:
                    buf.append(lines[i].strip())
            i += 1
            body = "\n".join(buf).strip()
            body = body[2:]
            if body.endswith("$$"):
                body = body[:-2]
            out.append('<pre class="math">' + esc(body.strip()) + "</pre>")
            continue

        # שורה של כמה תמונות זו לצד זו
        if ROW_RE.match(s):
            parts = IMG_ONE_RE.findall(s)
            cells = []
            for cap, src in parts:
                cap = cap.strip(); src = src.strip()
                cells.append(
                    '<figure class="fig-row__item"><img src="%s" alt="%s" loading="lazy">'
                    "<figcaption>%s</figcaption></figure>"
                    % (esc(src), esc(cap), inline(cap))
                )
            out.append('<div class="fig-row">' + "".join(cells) + "</div>")
            i += 1
            continue

        # תמונה
        m = IMAGE_RE.match(s)
        if m:
            cap = m.group(1).strip()
            src = m.group(2).strip()
            out.append(
                '<figure><img src="%s" alt="%s" loading="lazy">'
                "<figcaption>%s</figcaption></figure>"
                % (esc(src), esc(cap), inline(cap))
            )
            i += 1
            continue

        # כותרת
        m = HEADING_RE.match(s)
        if m:
            lvl = min(len(m.group(1)), 4)
            raw = m.group(2).strip()
            out.append('<h%d id="%s">%s</h%d>' % (lvl, esc(heading_id(raw)), inline(raw), lvl))
            i += 1
            continue

        # קו אופקי
        if HR_RE.match(s):
            out.append("<hr>")
            i += 1
            continue

        # טבלה
        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            out.append(render_table(rows))
            continue

        # ציטוט
        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append('<blockquote class="note">' + "<br>".join(inline(b) for b in buf) + "</blockquote>")
            continue

        # רשימה
        if UL_RE.match(line) or OL_RE.match(line):
            html_list, i = render_list(lines, i)
            out.append(html_list)
            continue

        # פסקה
        buf = [s]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith(("|", "```", "#", ">", "!["))
                    or UL_RE.match(lines[i]) or OL_RE.match(lines[i])
                    or HR_RE.match(nxt)):
                break
            buf.append(nxt)
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")

    return "\n".join(out)


def main():
    if len(sys.argv) < 2:
        print("usage: md_to_html.py <file.md>", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        sys.stdout.write(render_md(f.read()))


if __name__ == "__main__":
    main()
