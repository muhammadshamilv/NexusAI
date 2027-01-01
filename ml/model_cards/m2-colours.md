# M2: colour reader (version 1, rules)

**Job.** Name the colour of a person's top and trousers, or of a vehicle or bag, from the pixels of its box.

**How it works.** No training. Each pixel gets a colour name from fixed brightness/colour rules, the names are
counted inside a fixed part of the box (top, trousers, car body, bag), and the most common name wins only if it
covers at least 45% of the pixels. Otherwise the answer is "mixed". It reads up to 5 crops per track. Black-and-white
video gives "unknown". One measured fix: a grey reading whose median brightness is at least 124 is called white.

**Measured on.** 75 colour readings that a person checked by eye in the app (9 more were "can't tell" and are not counted).
Mostly one dim CCTV video, so the numbers are rough.

| Version | Right, out of 75 |
|---|---|
| Rules only | 43 |
| Rules + white/grey fix (the one in use) | **48 (64%)** |
| Rules + white balance (average) | 45 |
| Rules + white balance (median) | 42 |
| Small learned model (logistic regression), tested on videos it had not seen | 41 of 65 (rules alone: 42 of 65) |

The learned model and white balance were tried and **not adopted**: neither beat the simple rules.

**Known weak spots.**
- White read as grey in dim light (brightness alone cannot always separate them).
- Black read as grey, and dark shadows.
- A video with a strong blue colour cast: 3 of 11 right (white, black and red cars read as blue). White balance did not fix it.
- A single "grey" for light and dark grey.
- Only colours from video frames. The box can include a neighbour or a pram.

**What people's checks do.** A person's check corrects that item everywhere (links included) and never overwrites the
computer's original reading in the database.

**Not for.** Identifying or accusing anyone. It describes clothing colour only.
