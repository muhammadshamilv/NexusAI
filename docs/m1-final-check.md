# M1 final check (2 January 2027)

Done after the first M1 write-up (`m1-results.md`). Everything below was measured on the Mac.

## 1. Where the pretrained model misses people (39 validation frames)

After removing one broken label (a box 1 pixel tall), the pretrained `yolo26m` finds **136 of 168** hand-drawn people at
the strict overlap of 0.5 (81%) and **154 of 168** at a looser overlap of 0.3 (92%). Only **14 (8%)** have no box even
at 0.3. So about 11 points of the "misses" are boxes that disagree, not people the model cannot see.

By person height (before the label fix): under 40 px 6 of 8, 40 to 80 px 38 of 53, 80 to 160 px 62 of 78,
160 px and more 28 of 30.

Looking at the worst frames by eye, the misses are of three kinds:
1. Found, but the box differs: the model boxes only the visible part of a person behind chairs; our box includes hidden legs.
2. People standing on top of each other: the one behind is lost.
3. Tiny people far away on the outdoor camera, and one close, blurred person half hidden behind a railing.

## 2. Our CCTV clips hold almost no bags

Frames with a possible bag at low confidence, out of 150 per camera: test cameras 0, 4, 3; most train cameras 0 to 3
(two train cameras show 28 and 38, and one of those has no people, so they are probably false alarms).
Bags therefore cannot be tested fairly, or learned well, from these clips.

## 3. Bag test on public pictures (COCO val2017, never used in training)

300 pictures with small bags (bag shorter than 15% of the picture height): 276 backpacks, 386 handbags, 197 suitcases.
mAP50-95 per class (image size 960):

| Model | All | Person | Backpack | Handbag | Suitcase |
|---|---|---|---|---|---|
| yolo26s pretrained | 0.443 | 0.601 | 0.210 | 0.245 | 0.426 |
| yolo26s fine-tuned by us | 0.390 | 0.553 | 0.165 | 0.203 | 0.371 |
| yolo26m pretrained (in use) | **0.483** | 0.626 | **0.264** | **0.309** | **0.460** |

## 4. Does the closer-look step help?

Same 300 pictures, confidence 0.4, a box counts when the class is right and overlap is at least 50%.

| | Plain detector | With closer look |
|---|---|---|
| Bags found (of 859) | 32% | 42% |
| False bag boxes | 82 | 219 |
| People found | 72% | 71% |

## Decision

Keep the pretrained `yolo26m` with the closer-look step. Our fine-tuned model did not reach the target (+0.05 over the
same pretrained model): +0.004 on CCTV test frames and -0.053 on the COCO bag pictures.

## Not done, and limits

- The bag pictures are not CCTV. They show whether a model can find small bags at all.
- One run per model, no confidence intervals.
- Four extra MEVA clips (new cameras) were downloaded for a fresh hand-labelled test, but no frames were labelled, so there
  is no new CCTV test set.
- Bags on real CCTV remain unmeasured. The statement, the colour reader and a human reviewer cover the gap.
