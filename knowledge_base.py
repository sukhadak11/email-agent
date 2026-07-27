"""Stand-in for a real knowledge base / vector store.

Swap search_docs() for a real retriever (e.g. Chroma, LanceDB, pgvector)
without touching any node code — the node only cares about the function
signature: query in, list[str] out.
"""

FAQ = [
    ("password reset", "Reset your password via Settings > Security > Change Password. "
                        "Passwords need 12+ characters with upper, lower, numbers, and symbols."),
    ("dark mode", "Dark mode is available on web today (Settings > Appearance). "
                  "Mobile dark mode is on our public roadmap for next quarter."),
    ("export pdf", "PDF export is under Reports > Export > PDF. If it crashes, try disabling "
                    "'high-resolution charts' in Export settings — that's a known workaround."),
    ("api 504", "504 errors on the API usually mean a request exceeded our 30s timeout. "
                "Break large batch calls into pages of 100 items or fewer."),
    ("billing", "Refunds for duplicate charges are processed automatically within 3-5 business "
                "days once confirmed by billing support."),
]


def search_docs(query: str, k: int = 3) -> list[str]:
    query_lower = query.lower()
    scored = []
    for keywords, answer in FAQ:
        overlap = sum(1 for word in keywords.split() if word in query_lower)
        if overlap:
            scored.append((overlap, answer))
    scored.sort(key=lambda x: -x[0])
    results = [answer for _, answer in scored[:k]]
    return results or ["No matching documentation found."]
