"""Compare passages using character overlap and related training tickets on CPU."""
from sklearn.feature_extraction.text import TfidfVectorizer

DOCUMENT_CATEGORIES = {"damaged-items": "Damaged item", "returns": "Returns",
                       "shipping-delays": "Shipping delay", "billing-errors": "Billing error"}


class CharacterSearch:
    def __init__(self, passages, training):
        self.passages = passages
        self.labels = [row["category"] for row in training]
        self.encoder = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        documents = [f"{p.heading} {p.title} {p.text}" for p in passages]
        matrix = self.encoder.fit_transform(documents + [row["ticket"] for row in training])
        self.sections = matrix[:len(passages)]
        self.tickets = matrix[len(passages):]

    def search(self, text, limit=3):
        query = self.encoder.transform([text])
        direct = (self.sections @ query.T).toarray().ravel()
        related = (self.tickets @ query.T).toarray().ravel()
        affinity = {}
        for category, score in zip(self.labels, related):
            affinity[category] = max(affinity.get(category, 0), score)
        ranked = []
        for passage, overlap in zip(self.passages, direct):
            category = DOCUMENT_CATEGORIES.get(passage.id.split("#")[0])
            score = 0.65 * overlap + 0.35 * affinity.get(category, 0)
            if score >= 0.12:
                ranked.append((score, passage.id))
        return [pid for _, pid in sorted(ranked, key=lambda item: (-item[0], item[1]))[:limit]]
