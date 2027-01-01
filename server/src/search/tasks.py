from celery import shared_task


@shared_task(name="search.embed_sentence")
def embed_sentence(text: str) -> list[float]:
    """Runs on the worker, where the picture model is kept loaded."""
    from processing import inference

    return inference.embed_sentence(text)
