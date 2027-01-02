# M1: object detector (pretrained YOLO26m plus a closer-look step)

**Job.** Find people, backpacks, handbags, suitcases, bicycles, cars, motorcycles, buses and trucks in a frame and draw a box on each.

**How it works.** The pretrained `yolo26m` model (COCO) finds objects on the whole frame. Duplicate boxes are removed. Then each
person is cut out with a margin, enlarged, and searched again for bags at a low confidence. Bags found this way are shown as
"possible bag, low confidence". "No bag found" never means "no bag".

**We trained our own model too, and did not use it.** A fine-tuned `yolo26s` (117 hand-checked CCTV frames, 1,000 COCO pictures)
scored +0.004 mAP50-95 over the same pretrained small model on our 45 test frames (target +0.05), and 0.053 lower on 300 held-out
COCO bag pictures. The pretrained medium model stays in use. Weights are not stored in Git.

**Measured on.**

| Check | Result |
|---|---|
| People found on 168 hand-drawn validation boxes (overlap 0.5 / 0.3) | 81% / 92% (14 really missed) |
| Bag test, 300 held-out COCO pictures with small bags, mAP50-95: pretrained small / ours / pretrained medium | 0.443 / 0.390 / **0.483** |
| Bags found, plain detector / with closer look | 32% / 42% (false bag boxes 82 / 219) |

**Known weak spots.**
- Bags: even the best model finds under half of small bags (backpack mAP50-95 0.26, handbag 0.31).
- People who are seated, behind chairs or tables, standing behind another person, blurred, or about 40 px tall.
- Our hand-drawn boxes are about 10% taller than the pretrained model's, so strict scores read lower than what a person would accept.
- Our CCTV clips hold very few bags, so bag performance on CCTV was **not** measured; the bag test uses COCO pictures.

**Not for.** Identifying or accusing anyone. It finds objects and people as shapes and never reads faces.
