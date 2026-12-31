# M1 object detector - results

M1 finds people, bags and vehicles in CCTV frames. It uses the nine classes in the brief
(person, backpack, handbag, suitcase, bicycle, car, motorcycle, bus, truck).

## Data

- 15 MEVA videos (one per camera, CC BY 4.0). 201 frames were hand-labelled and split BY CAMERA:
  train 117, validation 39, test 45. Test frames were never used for training or tuning.
- 1,000 COCO pictures (CC BY 4.0) were mixed into training so the model keeps what it already knew.
- Training frames were first pre-labelled by the pretrained model and then corrected by hand.
  About 73% of the training boxes were left unchanged, so they are the model's own boxes.
- The validation and test frames were labelled by hand from scratch (no model boxes shown).

## Scores (mAP50-95, higher is better)

| Model | Validation (39 frames) | Test (45 frames) |
|---|---|---|
| yolo26s pretrained | 0.289 | 0.165 |
| yolo11s pretrained | 0.286 | 0.158 |
| Run 1: yolo26s fine-tuned, 20 epochs (last.pt) | not recorded | 0.168 |
| Run 2: yolo26s fine-tuned, 25 epochs, best epoch (best.pt) | 0.302 | 0.169 |

Target from the brief: +0.05 over the same pretrained model on the blind test frames.
Result: **+0.004. The target was not met.**

Run 2 test scores per class (mAP50-95): person 0.176, backpack 0.029, handbag 0.008,
bicycle 0.250, car 0.397, truck 0.156.

## What we found

1. **The labels limited the result, not the training.** Most training boxes are the pretrained
   model's own boxes, so fine-tuning added almost nothing new. Both runs gave about +0.003 to +0.004.
2. **Box style differs.** Our hand-drawn boxes are about 10% taller than the pretrained model's.
   A model that copies its own boxes scores well against model-made labels and badly against ours.
3. **Early stopping went wrong in the first run.** The first validation set contained the model's own
   boxes, so training "peaked" at epoch 1 and stopped. We rebuilt the validation set by hand and
   fixed the schedule.
4. **Colab validation numbers in run 2 are not valid.** The Drive copy of the data still had the old
   validation labels (254 boxes). Those scores (0.44 and 0.54) are not reported as results.
   The numbers in the table above were measured on the correct labels, on the Mac.
5. **Rare classes are too small to judge.** Backpack, handbag and suitcase have only a few boxes in
   validation and test. Their scores are not reliable.
6. **Test frames were scored twice** (once per fine-tuned model). Nothing was tuned on them.
   The choice of best.pt (epoch 4) was made on the validation frames before looking at the test.

## What would improve it

- Re-label the 117 training frames by hand from scratch (the real fix for finding 1 and 2).
- Or convert MEVA's official boxes. They only cover people and vehicles in annotated activities,
  and "vehicle" is not split into car, truck and bus, so this needs care.

## Pipeline check on the hand-labelled validation frames

The detector is wrapped in a small pipeline: it runs at three input sizes, removes duplicate boxes,
and takes a closer look at each person (enlarged crop) for backpacks, handbags and suitcases.
We counted how many of the 252 hand-drawn validation boxes each model finds (right class,
overlap of at least 50%) and how many boxes match nothing we labelled. Confidence cut-off 0.4.

| Model and mode | Boxes found | False boxes |
|---|---|---|
| Pretrained yolo26s, plain | 67% | 16 |
| Pretrained yolo26s, pipeline | 76% | 39 |
| Our fine-tuned model, plain | 70% | 19 |
| Our fine-tuned model, pipeline | 78% | 48 |

Bigger pretrained models, same check (pipeline mode, 252 boxes):

| Model | Boxes found | False boxes |
|---|---|---|
| Pretrained yolo26s (small) | 76% | 39 |
| Pretrained yolo26m (medium) | 82% | 41 |
| Pretrained yolo26l (large) | 83% | 41 |

- The bigger pretrained models find 6 to 7 points more boxes than the small one, with about the same false boxes.
  This is a larger gain than our own fine-tuning gave. Medium and large are within one point of each other.
- Handbags (7 in validation): none of the bigger models found any, so bags are not fixed by model size.
- The pipeline raises the share of boxes found by about 9 points for both small models, with more false boxes.
- The two models are within 2 to 3 points of each other. With 39 frames this is not a real difference.
- Cars: ours 100% vs 88%. Trucks: pretrained 75% vs 62%. Persons: equal (75%).
- Bags stay weak. Handbags (7 in validation): pretrained pipeline finds 1, ours finds 0 and adds
  17 false bag boxes. Some of the "false" boxes may be real objects we did not label.

## Checks on pictures and a video that are not in the data set

- One street picture (768 pixels wide): at input size 1280 both models missed a large car cut off by the
  picture edge; at sizes 640 and 960 it was found. Input size must match the picture, so the pipeline
  uses several sizes. The pretrained model also found the backpack here; ours did not.
- One 30-second street clip (stock footage, not stored in the project), one frame per second,
  both models side by side: both find the people, vans, cars and bicycle. Ours found more small,
  far-away people, a far bicycle and a handbag in some frames. Bags were found in 11 frames (ours)
  and 9 frames (pretrained), but we cannot tell how many were real.
- The evidence is mixed. We read it as: the two models are about equal.

## Use in the system

The detector used by the demo is the pretrained **yolo26m** (medium) with the pipeline above. It finds
more of our hand-labelled boxes than the small model and our fine-tuned model, is smaller and faster than
the large one, and does not depend on a model file we made. The choice was made on the validation frames.
The test frames were not used for it.
Bag detections are shown only as "possible bag, low confidence". "No bag found" never means
"no bag": the statement, M2 and a human reviewer cover this gap. Model files are not stored in Git.

## Credits

MEVA video: Kitware, CC BY 4.0. COCO annotations: COCO Consortium, CC BY 4.0.
Labelling tool: Label Studio.
