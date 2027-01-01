# M3: search by sentence, and clothing types (untrained)

**Job.** Put a sentence and a picture of a person in the same space so that "a man in a blue hoodie" ranks people.
Also tested: reading clothing types (hoodie, jacket, trousers, shorts, hat, helmet, bag) the same way, with no training.

**Models compared, both untrained.** SigLIP 2 base (`google/siglip2-base-patch16-224`) and CLIP ViT-B/16.
SigLIP 2 text is lower-cased and padded to 64 tokens, as the model expects.

**Measured on.** 54 people cut from 4 videos or pictures, 27 of them with a sentence that a person wrote. The
sentence is searched against all 54 people. With so few, numbers could move by about ten points.

## Search by sentence

| | top 1 | top 5 | top 10 | mean reciprocal rank |
|---|---|---|---|---|
| **SigLIP 2** | **22%** | **37%** | **48%** | 0.31 |
| CLIP | 15% | 22% | 30% | 0.21 |
| Guessing | 2% | 9% | 19% | |

Decision: use SigLIP 2, untrained. Fine-tuning (LoRA) is **cut**: 54 people is far too few to train on, and the brief
allows using it untrained and reporting that.

**Failure check by person size (SigLIP 2, sentences with the right person in the top 10).**
Large people (over 102 pixels tall in the frame): 8 of 9. Medium (41 to 102): 4 of 9. Small (under 41): **1 of 9**.
Search works on people who are big enough to see clothes on and fails on tiny, far-away people.
By video, the hardest had 8 of 17 found; the others 5 of 10, so size matters more than which video.

## Clothing types read without training (SigLIP 2)

| Question | Right | Always guessing the most common answer |
|---|---|---|
| Top | 21 of 40 | 24 |
| Legs | 13 of 48 | 46 |
| Head | 22 of 33 | 22 |
| Bag | 21 of 36 | 18 |

**Not adopted.** It is no better than guessing the most common answer. It called most trousers "shorts" (34 of 46),
missed every hat (10 of 10) and most bags (11 of 14), and called shirts "jackets". Nearly everyone in the videos wears
trousers and has nothing on their head, so there are too few shorts and helmets to learn from. Clothing types stay unread
until there is real labelled data for them.

**Not for.** Identifying or accusing anyone. Search ranks people who look like a description. It never says who someone is.
