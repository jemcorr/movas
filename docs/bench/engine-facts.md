# Engine facts: four-stroke explainer check

Checked 2026-11-24 against Wikipedia pages (used as pointers to their cited sources, as the brief allows) and one secondary source for the redline range. No textbook or manufacturer page was reached.

| # | Claim | Verdict | Corrected wording | Source | Quote |
|---|---|---|---|---|---|
| 1 | Four strokes in order (intake, compression, power, exhaust), 2 revolutions, 720 degrees | Confirmed | None | https://en.wikipedia.org/wiki/Four-stroke_engine | "assuming all 4 strokes take 720° of crankshaft rotation" |
| 2a | Idealised: intake valve open only in intake, exhaust only in exhaust, both closed in compression and power | Confirmed | None. Source states the intake, compression and exhaust states; it does not state the power-stroke valve state. | https://en.wikipedia.org/wiki/Four-stroke_engine | "Both the intake and exhaust valves are closed during this stage." |
| 2b | Real timing adds overlap, early opening, late closing | Confirmed | None | https://en.wikipedia.org/wiki/Valve_timing | "both the intake and exhaust valves are open"; "Either valve opens before the piston head reaches top dead centre"; "valves close after top dead centre" is called valve lag |
| 3 | Inline-four firing order 1-3-4-2 most common; 1-2-4-3 alternative | Confirmed | Say "typically" and "some British engines" for 1-2-4-3 | https://en.wikipedia.org/wiki/Firing_order | "Straight-four engines typically use a firing order of 1-3-4-2, however some British engines used a firing order of 1-2-4-3." |
| 4 | Ideal Otto cycle: two isentropic and two constant-volume processes; gamma about 1.4 for air | Confirmed | Quoted text does not include the PV^γ = constant line. It is the standard isentropic relation for an ideal gas. | https://en.wikipedia.org/wiki/Otto_cycle | "Since the γ for air is 1.4" |
| 5 | Petrol car compression ratio about 10:1 | Needs correction | "about 10:1, typically 8:1 to 12:1" | https://en.wikipedia.org/wiki/Compression_ratio | "compression ratios have typically been between 8:1 and 12:1" (passenger-car petrol, past 20 years) |
| 6a | Petrol car idle roughly 600 to 1,000 rpm | Confirmed | None | https://en.wikipedia.org/wiki/Idle_speed | "For a passenger car engine, idle speed is customarily between 600 and 1000 rpm." |
| 6b | Petrol car redline roughly 6,000 to 7,000 rpm | Unverified | Only a secondary source was reached. Wikipedia's Redline page is a disambiguation page with no range. Keep it as "roughly" or drop it until a primary source is found. | https://www.motor1.com/features/815593/why-cars-have-redlines-what-happens-if-you-exceed-them/ | "A typical passenger-car gasoline engine might have a redline between 6,000 and 7,000 RPM," |
| 7 | At 3,000 rpm each cylinder fires 25 times per second (3000 / 60 / 2) | Confirmed | None. Arithmetic: 3000/60 = 50 crank revolutions per second; one firing per 720 degrees gives 25 per second. | https://en.wikipedia.org/wiki/Four-stroke_engine | "assuming all 4 strokes take 720° of crankshaft rotation" (one power stroke per cycle) |
| 8 | Spark fires near TDC at end of compression, slightly before it (advance) | Confirmed | Say "near the end of the compression stroke, advanced before top dead centre (BTDC)" | https://en.wikipedia.org/wiki/Ignition_timing | "near the end of the compression stroke"; "advanced before top dead center (BTDC)" |
| 9 | Ideal Otto efficiency 1 - 1/r^(γ-1); r = 10, γ = 1.4 gives about 60.2% | Confirmed | None. Arithmetic: 10^0.4 = 2.5119; 1/2.5119 = 0.3981; 1 - 0.3981 = 0.6019. Ideal cold air-standard value, not a real engine figure. | https://en.wikipedia.org/wiki/Otto_cycle | Efficiency formula η = 1 − 1/r^(γ−1) (read from the page's equation markup, not a quoted sentence) |

## Claim lines

1. Confirmed. Four strokes, two crank revolutions, 720 degrees: https://en.wikipedia.org/wiki/Four-stroke_engine ("assuming all 4 strokes take 720° of crankshaft rotation").
2. Confirmed for intake, compression and exhaust valve states. The power-stroke valve state is not in the source; keep "both closed during power" as textbook idealisation. Real timing: overlap, early opening and late closing confirmed at https://en.wikipedia.org/wiki/Valve_timing.
3. Confirmed. 1-3-4-2 is typical; 1-2-4-3 is the alternative used by some British engines: https://en.wikipedia.org/wiki/Firing_order.
4. Confirmed. Two isentropic and two constant-volume processes, gamma 1.4 for air: https://en.wikipedia.org/wiki/Otto_cycle ("Since the γ for air is 1.4").
5. Needs correction. Write "about 10:1, typically 8:1 to 12:1": https://en.wikipedia.org/wiki/Compression_ratio ("typically been between 8:1 and 12:1").
6. Idle confirmed: https://en.wikipedia.org/wiki/Idle_speed ("customarily between 600 and 1000 rpm"). Redline unverified: only the Motor1 page gives 6,000 to 7,000 rpm, and no primary source was reached.
7. Confirmed by arithmetic (3000 / 60 / 2 = 25) and the one-firing-per-720-degrees rule at https://en.wikipedia.org/wiki/Four-stroke_engine.
8. Confirmed: https://en.wikipedia.org/wiki/Ignition_timing ("advanced before top dead center (BTDC)").
9. Confirmed. Formula from https://en.wikipedia.org/wiki/Otto_cycle; 10^0.4 gives 60.2%.

## Counts (11 atomic facts)

- Confirmed: 9 (1, 2a, 2b, 3, 4, 6a, 7, 8, 9)
- Needs correction: 1 (5)
- Unverified: 1 (6b, redline range)
- Contradicted: 0

## Sources tried

Wikipedia pages (Four-stroke engine, Valve timing, Firing order, Otto cycle, Compression ratio, Ignition timing, Idle speed, Redline), Motor1 redline article, and web search. Not reached: Britannica full text, MIT or Purdue course notes as fetched pages, SAE or manufacturer documents.
