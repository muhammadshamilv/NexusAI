from .models import Link


def current_review(link: Link):
    """The newest decision is the current one. The rest stays as history."""
    reviews = list(link.reviews.all())  # newest first (see Meta.ordering); prefetched by the query
    return reviews[0] if reviews else None


def to_link(link: Link) -> dict:
    review = current_review(link)
    return {
        "id": str(link.id),
        "observation_a_id": str(link.observation_a_id) if link.observation_a_id else None,
        "observation_b_id": str(link.observation_b_id) if link.observation_b_id else None,
        "evidence_a_id": str(link.evidence_a_id),
        "evidence_b_id": str(link.evidence_b_id),
        "strength": link.strength,
        "score": round(link.score, 3),
        "rank_score": link.values.get("m5_score", round(link.score, 3)),  # what the list is ordered by
        "reasons": link.reasons,
        "labels": link.labels,
        "model_version": link.model_version,
        "needs_review": link.needs_review,
        "decision": review.decision if review else None,  # None means: still only a suggestion
        "decided_by": review.user.name if review else None,
        "decided_at": review.created_at if review else None,
        "note": review.note if review else "",
        "decision_count": len(link.reviews.all()),
        "created_at": link.created_at,
    }
