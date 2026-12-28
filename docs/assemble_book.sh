#!/usr/bin/env bash
# מרכיב את ספר הפרויקט לקובץ אחד: docs/ספר-פרויקט.html (לפתיחה בדפדפן / הדפסה ל-PDF)
# ולהעתקת Markdown מאוחדת לשורש הפרויקט.
set -euo pipefail
cd "$(dirname "$0")"

PY=/c/Users/User/AppData/Local/Programs/Python/Python313/python.exe
BOOK="ספר-פרויקט.html"
TEMPLATE="ספר-פרויקט.md"
CHAPTERS=(
  פרק-1-הצעת-הפרויקט פרק-2-תקציר-ומבוא פרק-3-אפיון-וניתוח-דרישות
  פרק-4-האלגוריתם-המרכזי פרק-5-ארכיטקטורה-ועיצוב-תוכנה
  פרק-6-מימוש-בדיקות-וסיכום
)

# --- קובץ HTML אחד ---
{
  printf '<!DOCTYPE html>\n<html lang="he" dir="rtl">\n<head>\n<meta charset="utf-8">\n'
  printf '<title>Smart Stay — ספר פרויקט</title>\n</head>\n<body>\n'
  printf '<div class="book" dir="rtl">\n'

  # שער ותוכן עניינים (ללא CSS fragment, בלי הערות התבנית)
  awk '/<!--CSS_FRAGMENT-->/ {exit} {print}' "$TEMPLATE" \
    | PYTHONIOENCODING=utf-8 "$PY" -c "
import re, sys
data = sys.stdin.buffer.read().decode('utf-8', 'replace')
sys.stdout.buffer.write(re.sub(r'<!--.*?-->', '', data, flags=re.S).encode('utf-8'))
"

  # עיצוב
  cat "ספר-פרויקט-css.html"

  for ch in "${CHAPTERS[@]}"; do
    printf '<section class="chapter" dir="rtl">\n'
    PYTHONIOENCODING=utf-8 "$PY" md_to_html.py "${ch}.md"
    printf '\n</section>\n'
  done

  printf '</div>\n'
  printf '</body>\n</html>\n'
} \
  | sed -e '/<!--CHAPTER:/d' \
  | awk '
      /<!--CSS_FRAGMENT-->/ {
        while ((getline line < "ספר-פרויקט-css.html") > 0) print line
        close("ספר-פרויקט-css.html")
        next
      }
      { print }
    ' > "$BOOK"

# --- Markdown מאוחד (לשורש הפרויקט) ---
{
  awk '/<!--CSS_FRAGMENT-->/ {exit} {print}' "$TEMPLATE" | sed '/<!--.*-->/d'
  for ch in "${CHAPTERS[@]}"; do
    printf '\n\n<div class="chapter"></div>\n\n'
    cat "${ch}.md"
    printf '\n'
  done
} > "../ספר-פרויקט.md"

echo "נבנה: docs/$BOOK"
echo "נבנה: ספר-פרויקט.md"
