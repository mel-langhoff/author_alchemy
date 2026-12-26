"""Conservative offline command routing; never modifies manuscript directly."""
import re
RULES = {
 'spelling': r'\b(spell\w*|typos?)\b', 'grammar': r'\b(grammar|grammatical)\b',
 'dialogue': r'\b(dialogue|quotes|quotation)\b', 'spacing': r'\b(spacing|whitespace|double spaces)\b',
 'layout': r'\b(margins?|gutter|layout|page size|contents|page numbers?)\b',
 'replace': r'\breplace\b', 'find': r'\b(find|search)\b',
 'read_aloud': r'\b(read aloud|read (?:the |my |this )?(?:book|manuscript|chapter|selection)|read (?:it|this) to me|narrat\w*|read to me)\b',
 'preview': r'\b(preview|print)\b', 'reading': r'\b(reading|facing pages)\b',
 'chapters': r'\b(reorder|arrange chapters)\b', 'cover': r'\bcover\b',
 'export': r'\b(export|convert|pdf|docx|epub)\b',
}
def route(prompt):
    if re.search(r"\b(don't|do not|never|without)\b",prompt,re.I): return []
    return [key for key,pattern in RULES.items() if re.search(pattern,prompt,re.I)]
