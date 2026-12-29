"""
Suggestions (DA-27, KON-10, ADR-0117): the calendar (planner) and the
treatment plan (careplan) both take suggestions from a professional or the
assistant. The tables stay apart (ADR-0051: entries of the calendar have no
duration), the words are one: where a suggestion comes from, and the states
every suggestion passes. The database knows them too (CHECK constraints,
ADR-0114; core 0008 ends a suggestion whose sender deleted their account).
"""

SELF, PROFESSIONAL, ASSISTANT = "self", "professional", "assistant"
TOPIC = "topic"  # a topic's own suggestion, e.g. strength training in the menopause (Zielgruppen Z1)
ORIGINS = (SELF, PROFESSIONAL, ASSISTANT, TOPIC)

# The states a suggestion has in both apps; each app adds its own after acceptance
# (calendar: planned, done, skipped; plan: active, ended).
SUGGESTED, DECLINED = "suggested", "declined"
