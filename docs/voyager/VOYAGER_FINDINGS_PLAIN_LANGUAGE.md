# Voyager — What We Found, in Plain Language

**A non-technical summary of Voyager's (formerly OBRI) neuroscience findings. 2026-11-30.**

*This is an internal draft written for a general audience. It is honest about what has and has not
been shown. Publication is not yet authorized — this document exists so that, when the time comes,
the science can be explained clearly and without overclaiming. The full technical version with every
number traced to its source is `docs/voyager/RECONSTRUCTION_BUDGET_SYNTHESIS.md`.*

---

## The question we are asking

If you wanted to make a working copy of one individual brain's *function* — not a generic brain, but
*this* animal's — what would you actually have to measure? A wiring diagram? The cell types? The
genes? The shapes of the neurons? Or something you can only get by directly measuring how each
connection behaves?

Voyager has spent its effort turning that question into many small, concrete, checkable experiments
on **real, openly-available biological data**, and reporting the answers honestly — including when the
answer is "no," and including when our own first guess turned out to be wrong.

## The short answer

**To capture what makes one individual's brain function specific, you have to directly measure the
strength and dynamics of its connections. The cheaper shortcuts we tested do not substitute for that
measurement.** A wiring diagram plus a catalogue of cell types gets you the *generic* behaviour that
any similar brain would show. It does not get you the individual's own deviations.

That is a strong, careful statement — and it comes with equally important limits (below).

## What we showed, and how sure we are

We sort every finding into one of six honesty buckets: (1) a solid measured fact; (2) a real result
that only holds for the specific method or dataset we tested; (3) a well-powered "no"; (4) a result
where we did not have enough data to be sure; (5) an idea we want to test but have not; (6) a
long-term goal. Most of our individual-brain results are bucket (2) or (3) — real but narrow, or a
careful "no." Very little is a sweeping "yes," and we say so.

**Things that worked (but only in a narrow, specific way):**

- **Measuring a connection's own behaviour lets you predict how it will behave in a situation you
  held back** — for synapses, in aggregate, in mammalian cortex data. This is our one genuine
  "reconstruction" success, and it is exactly at the level of *direct functional measurement*.
- **An individual animal's "tuning fingerprint" is real and stable over weeks.** In one dataset of
  head-direction brain cells, each animal's pattern was individual enough to re-identify, and it
  persisted across sessions. We confirmed this on a fresh animal we had not looked at before. This is
  a *necessary ingredient* for individual reconstruction — not reconstruction itself.
- **An animal's own measured stimulation map predicts how its cells respond to a stimulation level we
  withheld** — better than generic models. One animal, within one session only.

**Things that did NOT work (honest "no"s):**

- You **cannot** recover an individual neuron's fine spike timing just from its cell type and a basic
  model — what looks like an individual signal turns out to be overall excitability, not a
  reconstructable fingerprint.
- Cell **shape** (beyond overall size), **gene-expression panels**, and **wiring-diagram topology**
  each added essentially nothing beyond already knowing the cell type and size. We tested the shape
  question at full statistical power and got a clean "no."
- A small circuit's exact textbook wiring did no better than randomly shuffled wiring at predicting
  its individual rhythm.

## The big new experiment this year, and its honest result

We opened a large, openly-available dataset of 139 mice doing the same task (the IBL Brain-Wide Map)
to ask a sharper question: can you reconstruct an individual's brain *dynamics* from watching its
activity, **without** knowing any of its wiring?

The honest result: yes, you can reconstruct moment-to-moment population activity well — but the part
that looked "individual-specific" is, under careful review, a **standard and expected effect**: to
reconstruct an animal's own single-trial activity you need that animal's own simultaneous recording,
because no other animal can supply the same trials. Meanwhile, the *stimulus tuning* turned out to be
**generic** — another animal's data predicted it just as well. So this is best described as a
**measurement requirement**, not the discovery of an individual fingerprint. We also tried a bigger,
fancier (GPU) model and it did **not** beat the simpler one, so we stopped rather than spend compute
chasing a flat result.

## A competitive result we are proud of — stated carefully

On one of our public single-neuron benchmarks, a well-chosen model (a "GIF/SRM" model) produced the
**best score submitted so far** (it raised the score by about 47%). An independent reviewer confirmed
the score is legitimate and leak-free. But we are explicit: about **45% of that edge is just getting
the cell's overall excitability right**, not reconstructing its fine individual timing — and it is a
**leading submitted score, not a world record (not "state of the art")** and not a publicly-verified
leaderboard number.

## What this is NOT

To be clear, because these topics invite exaggeration:

- This is **not** reconstructing consciousness, identity, memory, or a "mind." None of our work
  touches those.
- This is **not** a complete reconstruction of any brain, or even any whole circuit.
- The individual-brain result from the big mouse dataset is a **measurement requirement**, not proof
  of an "individual fingerprint" in that data.
- Our best competitive model is a **better score**, not a solved reconstruction.
- A "no" in our experiments means "this particular shortcut, on this particular data, did not work" —
  **not** "this is impossible in principle." We are careful to never claim universal impossibility.

## How we keep ourselves honest

We write down our analysis plan and freeze it **before** we look at the answer; we judge results by
whether their error bars clearly separate, not by a hopeful best guess; and every important positive
goes to an independent adversarial reviewer whose job is to break it. That process has repeatedly
caught and downgraded our *own* exciting-looking results — including two of our own competitive
entries, which we reported as downgraded and falsified. We treat that track record as a feature, not
an embarrassment.

## What's next (and still unanswered)

The most important open question — whether a genuine *individual* signal survives the strictest
controls — needs **long-term recordings that track the same cells over time**, which the big acute
datasets cannot provide. Getting that data (and a dataset that pairs measured wiring with function in
the same tissue) is the honest path forward. Until then, we report what we have: direct functional
measurement is the thing that carries individual-specific function in the cases we tested, the
cheaper shortcuts did not substitute for it, and the strongest individual-identity evidence lives in
stable tuning patterns over time — one dataset, carefully confirmed, and not yet shown to be general.
