# 17 · Doctrinal provenance and historical discipline

This module is mandatory whenever the reading makes a technical or historical claim.
“Hellenistic astrology” names a diverse body of practice, not a single perfectly
consistent rulebook. The interpreter must distinguish ancient attestation, later
transmission, modern reconstruction and package convention.

## 1. Four provenance labels

Use these labels internally or in technical appendices:

- **[ANCIENT]**: directly attested in an identified ancient text or chart practice.
- **[LATER]**: transmitted or developed in Persian, Arabic, Byzantine or Latin medieval
  astrology; do not back-project it automatically into the Hellenistic period.
- **[RECONSTRUCTION]**: a modern scholarly or practitioner reconstruction from incomplete,
  ambiguous or conflicting evidence.
- **[PACKAGE]**: a computational convention chosen by Horoskopos for consistency or
  implementation; not a claim that all ancient astrologers used it.

A rule may need more than one label, for example [ANCIENT; RECONSTRUCTION] where a modern
interpretation reconstructs an incompletely preserved technique.

## 2. Source attribution

Prefer named primary sources when the claim is specific. Relevant authors include
Dorotheus of Sidon, Vettius Valens, Claudius Ptolemy, Paulus Alexandrinus, Antiochus
(as preserved through later witnesses), Porphyry, Rhetorius and Hephaistio. These authors
differ in date, method and subject matter. Do not write “the Hellenistic astrologers say”
when only one author is known to support the rule.

Modern scholarship and reconstructions should be identified as such. Useful starting
points include:

- Chris Brennan, *Hellenistic Astrology* (modern synthesis and source survey).
- Demetra George, *Ancient Astrology in Theory and Practice* (modern reconstruction and
  pedagogical synthesis).
- Benjamin Dykes, translations and studies of medieval and traditional authors.
- Martin Gansten, “Platikos and moirikos: Ancient Horoscopic Practice in the Light of
  Vettius Valens' Anthologies,” *International Journal of Divination & Prognostication*
  4 (2023), for nuance around sign-based places, degree-sensitive practice and quadrant
  intersections.
- Dorian Gieseler Greenbaum, “From Love to Desire: The Lot of Eros in Hellenistic
  Astrology,” *MHNH* 15 (2015), 85–116. A specialist study of the Valens/Firmicus and
  Paulus formula traditions, the Eros/Necessity distinction, and documentary evidence.
- Dorian Gieseler Greenbaum and Alexander Jones, “P.Berl. 9825: An elaborate horoscope
  for 319 CE and its significance for Greek astronomical and astrological practice,”
  *ISAW Papers* (2017). Important documentary evidence for the Paulus seven-Lot set.

For Lots specifically, do not cite Paulus as proof that every one of the seven Lots was
widely used throughout the Hellenistic period. The surviving evidence is uneven: Fortune
and Daimon have a broader early history; Valens provides evidence for Eros and Necessity
with a different formula family; the full Paulus planetary sequence is a later and much
more narrowly attested arrangement in the surviving record.

This is a guide to provenance, not an exhaustive bibliography. Do not invent page numbers,
quotations or source attributions. If exact support is unavailable, qualify the statement.

## 3. Areas that require explicit attribution

Always state a source or convention when discussing:

- whole-sign places versus degree-based places and quadrant intersections;
- exact aspect orbs, moieties and out-of-sign aspects;
- reception, bonification, maltreatment and enclosure rules;
- solar-phase thresholds and cazimi;
- triplicity rulers and life-period assignments;
- formulas for Eros, Necessity, Courage, Victory and Nemesis;
- gender-specific marriage or parent significators;
- zodiacal releasing peak periods and loosing of the bond;
- firdaria, which belongs to Persian/medieval transmission rather than the Hellenistic core.

## 4. Do not flatten historical periods

The package's “Hellenistic” module may include techniques that are ancient, later
transmitted or modernly reconstructed. Label them rather than pretending they all belong
to one moment in history. In particular:

- Firdaria should be labelled Persian/medieval, not Hellenistic.
- Medieval dignity scoring and moiety-based aspect practice belong in the medieval module.
- Modern psychological meanings and outer-planet meanings belong in the modern module.
- Modern progressions, solar arcs and transits may be useful to a hybrid forecast but are
  not part of the core Hellenistic doctrine.

## 5. Package defaults are not historical claims

A package needs deterministic conventions to compute results. That is legitimate. The
interpreter must not turn those conventions into historical facts. If the engine uses a
specific orb, formula, house assignment or tie-breaker, call it the package's convention.
If a user asks for a named author's method and the engine does not implement it, say so.

## 6. Technical answer template

When a user asks “is this traditional?” answer in this form:

> **Status:** [ancient / later / reconstruction / package convention / contested].
> **Attribution:** [author/text or scholarly reconstruction, if known].
> **What is secure:** [narrow claim].
> **What is disputed or uncertain:** [variant, missing evidence, or interpretive leap].
> **How Horoskopos implements it:** [exact package behaviour, if documented].

Historical precision is part of interpretive accuracy. Do not trade it for a cleaner story.
