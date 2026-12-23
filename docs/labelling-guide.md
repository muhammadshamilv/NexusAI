# Labelling guide (version 1)

Why this exists: two people must give the same answer for the same picture. If a rule changes, change this guide first, then fix the old labels.

## 1. What we label

Frames from camera videos. We label the nine classes in shared/taxonomy.json: person, backpack, handbag, suitcase, bicycle, car, motorcycle, bus, truck.

Label ALL nine classes in EVERY frame. A backpack left unlabelled teaches the AI that backpacks are background.

## 2. Choosing frames

- At most one frame every 2 seconds from the same video.
- About 1 frame in 10 has nothing in it, so the AI also learns what "nothing" looks like.
- Use many cameras and times of day, not only one.

## 3. Drawing a box

- A tight rectangle around the visible part, with no empty space.
- Part of the object is hidden: box only the visible part, if you can still tell what it is.
- Smaller than about 20 pixels tall: do not label it.
- At the edge of the frame: label it if more than a third is visible.
- Crowds: one box per person. Boxes may overlap.
- Not labelled: reflections in glass, pictures on posters, screens, mannequins.

## 4. Class rules

- person: anyone, including a rider. A rider gets a person box and a separate vehicle box.
- backpack: worn on the back or shoulders, or held by its straps.
- handbag: carried by a handle or one strap.
- suitcase: rigid or wheeled travel case.
- Cannot tell which kind of bag: choose by shape. Still unsure: write "unsure" in the note field. Frames with an unsure item are never used in the test set.
- bicycle: pedals only. motorcycle: has an engine (scooters too).
- car: cars, taxis, vans, pickups. bus: buses. truck: lorries and large goods vehicles.

## 5. Colours (used in later steps)

- Only colours from shared/taxonomy.json.
- Judge the colour in the clearest, best-lit frame, not in shadow.
- Dark navy or black: if blue is visible in good light, it is blue. If you can only guess in the dark, it is black.
- No single colour covers most of the item (about 60 percent): mixed. Cannot see it: unknown. Never guess.

## 6. Test set rule

Test frames are labelled from scratch, not corrected from the AI's boxes, so the test is fair. Videos and cameras used for testing are never used for training.

## 7. Checking that we agree

Two people label the same 10 percent separately. Compute Cohen's kappa, a score of agreement beyond luck. 0.7 or higher is fine. Below 0.7: find the disagreements, fix this guide, then carry on.

## 8. Privacy

We label things, never identities. No names anywhere. Frames and crops stay on our computers and are never committed to Git.

## Change log

- v1, 23 December 2026: first version.
